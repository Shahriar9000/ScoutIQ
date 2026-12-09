import argparse,json,time
from kafka import KafkaProducer

p=argparse.ArgumentParser(); p.add_argument('--input',default='data/events.jsonl'); p.add_argument('--broker',default='localhost:9092'); p.add_argument('--skip',type=int,default=0); p.add_argument('--limit',type=int,default=0); p.add_argument('--delay',type=float,default=0.01); a=p.parse_args()
producer=KafkaProducer(bootstrap_servers=a.broker,acks='all',value_serializer=lambda x:json.dumps(x).encode(),key_serializer=lambda x:x.encode())
with open(a.input) as f:
    for i,line in enumerate(f):
        if i<a.skip: continue
        if a.limit and i>=a.skip+a.limit: break
        row=json.loads(line); producer.send('player-match-stats',key=row['player_id'],value=row).get(timeout=30); time.sleep(a.delay)
producer.flush(); producer.close()
