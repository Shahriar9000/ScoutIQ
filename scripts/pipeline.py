import argparse, os, time
from pyspark.sql import SparkSession, functions as F, types as T
from delta import configure_spark_with_delta_pip
from delta.tables import DeltaTable
FIELDS='event_id game_id player_id team_id player_name team_name position event_time source'.split()
NUM='minutes xg shots passes completed expected_completed'.split()
SCHEMA=T.StructType([T.StructField(n,T.StringType()) for n in FIELDS]+[T.StructField('season',T.IntegerType())]+[T.StructField(n,T.DoubleType()) for n in NUM])
FEATURES=['xg90','shots90','passes90','pass_rate','pass_above_expected']

def session(stream=False):
    b=SparkSession.builder.appName('ScoutIQ').config('spark.sql.extensions','io.delta.sql.DeltaSparkSessionExtension').config('spark.sql.catalog.spark_catalog','org.apache.spark.sql.delta.catalog.DeltaCatalog').config('spark.sql.shuffle.partitions',4)
    if not os.getenv('SPARK_MASTER'): b=b.master('local[2]')
    else: b=b.master(os.environ['SPARK_MASTER'])
    packages=['org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.3'] if stream else []
    return configure_spark_with_delta_pip(b,extra_packages=packages).getOrCreate()

def clean(df):
    valid=F.lit(True)
    for n in FIELDS+NUM+['season']: valid=valid & F.col(n).isNotNull()
    return df.filter(valid & (F.col('minutes')>0) & (F.col('passes')>=F.col('completed')) & (F.col('completed')>=0) & (F.col('xg')>=0) & (F.col('shots')>=0) & (F.col('expected_completed')>=0) & (F.col('expected_completed')<=F.col('passes')) & F.to_timestamp('event_time').isNotNull())

def refresh(spark,root):
    df=spark.read.format('delta').load(root+'/silver')
    profiles=df.groupBy('source','season','player_id','team_id','player_name','team_name','position').agg(*[F.sum(n).alias(n) for n in NUM],F.count('*').alias('matches'))
    for n in ['xg','shots','passes']: profiles=profiles.withColumn(n+'90',F.col(n)*90/F.col('minutes'))
    profiles=profiles.withColumn('pass_rate',F.when(F.col('passes')>0,F.col('completed')/F.col('passes'))).withColumn('pass_above_expected',F.when(F.col('passes')>0,(F.col('completed')-F.col('expected_completed'))/F.col('passes'))).filter('minutes >= 450').dropna(subset=FEATURES)
    profiles.write.format('delta').mode('overwrite').save(root+'/profiles')
    from pyspark.ml.feature import VectorAssembler
    from pyspark.ml.functions import vector_to_array
    # Separate cohorts to avoid mixing synthetic and real or different positions/seasons.
    groups=['source','season','position']; stats=profiles.groupBy(*groups).agg(*[f(n).alias(n+s) for n in FEATURES for f,s in [(F.avg,'_mean'),(F.stddev_pop,'_sd')]])
    z=profiles.join(stats,groups)
    for n in FEATURES: z=z.withColumn(n+'_z',F.when(F.col(n+'_sd')>0,(F.col(n)-F.col(n+'_mean'))/F.col(n+'_sd')).otherwise(0.))
    z=VectorAssembler(inputCols=[n+'_z' for n in FEATURES],outputCol='vector').transform(z).withColumn('vec',vector_to_array('vector'))
    target=z.groupBy(*groups,'team_id','team_name').agg(*[F.avg(n+'_z').alias(n+'_target') for n in FEATURES]).withColumnRenamed('team_id','target_id').withColumnRenamed('team_name','target_team')
    candidates=z.join(target,groups).filter(F.col('team_id')!=F.col('target_id'))
    dist=sum((F.col(n+'_z')-F.col(n+'_target'))**2 for n in FEATURES)
    candidates=candidates.withColumn('distance',F.sqrt(dist)).withColumn('fit_score',100/(1+F.col('distance')))
    candidates.select(*groups,'player_id','player_name','team_name','target_team','minutes','matches','fit_score',*FEATURES).write.format('delta').mode('overwrite').save(root+'/recommendations')
    candidates.select(*groups,'player_id','player_name','team_name','target_team','minutes','matches','fit_score',*FEATURES).write.mode('overwrite').parquet(root+'/dashboard')

def ingest(df,batch_id,spark,root):
    start=time.monotonic(); df=df.persist(); total=df.count()
    if not total: df.unpersist(); return
    df.write.format('delta').mode('append').save(root+'/bronze')
    good=clean(df).dropDuplicates(['event_id']); count=good.count()
    if count:
        path=root+'/silver'
        if DeltaTable.isDeltaTable(spark,path): DeltaTable.forPath(spark,path).alias('t').merge(good.alias('s'),'t.event_id = s.event_id').whenNotMatchedInsertAll().execute()
        else: good.write.format('delta').mode('overwrite').save(path)
        refresh(spark,root)
    print(f'batch={batch_id} input={total} valid_unique={count} elapsed_seconds={time.monotonic()-start:.2f}',flush=True); df.unpersist()

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('mode',choices=['batch','stream']); p.add_argument('--input',default='data/events.jsonl'); p.add_argument('--root',default='data/lake'); p.add_argument('--broker',default='localhost:9092'); p.add_argument('--available-now',action='store_true'); a=p.parse_args(); s=session(a.mode=='stream')
    if a.mode=='batch': ingest(s.read.schema(SCHEMA).json(a.input),0,s,a.root)
    else:
        df=s.readStream.format('kafka').option('kafka.bootstrap.servers',a.broker).option('subscribe','player-match-stats').option('startingOffsets','earliest').load().select(F.from_json(F.col('value').cast('string'),SCHEMA).alias('event')).select('event.*')
        w=df.writeStream.option('checkpointLocation',a.root+'/checkpoint').foreachBatch(lambda d,i:ingest(d,i,s,a.root))
        q=(w.trigger(availableNow=True) if a.available_now else w.trigger(processingTime='10 seconds')).start(); q.awaitTermination()
    s.stop()
