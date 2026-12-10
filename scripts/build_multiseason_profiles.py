
"""Build seasonal and multi-season MLS scouting profiles."""

from pathlib import Path

from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F


INPUT_ROOT = "data/enriched"
OUTPUT_ROOT = "data/multi-season-lake"


def safe_rate(numerator, denominator, multiplier=1):
    return F.when(
        denominator > 0,
        numerator / denominator * multiplier
    ).otherwise(F.lit(None).cast("double"))


def add_metrics(df):
    """Compute correct weighted performance metrics."""

    return (
        df
        .withColumn(
            "xg90",
            safe_rate(F.col("total_xg"), F.col("minutes"), 90)
        )
        .withColumn(
            "shots90",
            safe_rate(F.col("total_shots"), F.col("minutes"), 90)
        )
        .withColumn(
            "passes90",
            safe_rate(F.col("pass_attempts"), F.col("minutes"), 90)
        )
        .withColumn(
            "pass_completion_pct",
            safe_rate(
                F.col("completed_passes"),
                F.col("pass_attempts"),
                100
            )
        )
        .withColumn(
            "expected_pass_completion_pct",
            safe_rate(
                F.col("expected_passes"),
                F.col("pass_attempts"),
                100
            )
        )
        .withColumn(
            "passing_above_expected_pp",
            F.col("pass_completion_pct")
            - F.col("expected_pass_completion_pct")
        )
        .withColumn(
            "interrupting_gplus90",
            safe_rate(
                F.col("total_interrupting_gplus"),
                F.col("defensive_minutes"),
                90
            )
        )
    )


def aggregates():
    return [
        F.sum("minutes").alias("minutes"),
        F.countDistinct("game_id").alias("matches"),
        F.sum("xg").alias("total_xg"),
        F.sum("shots").alias("total_shots"),
        F.sum("attempted_passes").alias("pass_attempts"),

        # Weight passing percentages by attempted passes.
        F.sum(
            F.col("attempted_passes")
            * F.col("pass_completion_percentage")
        ).alias("completed_passes"),

        F.sum(
            F.col("attempted_passes")
            * F.col("xpass_completion_percentage")
        ).alias("expected_passes"),

        F.sum(
            F.coalesce(
                F.col("interrupting_gplus"),
                F.lit(0.0)
            )
        ).alias("total_interrupting_gplus"),

        F.count("interrupting_gplus").alias(
            "defensive_observations"
        ),

        F.sum(
            F.when(
                F.col("interrupting_gplus").isNotNull(),
                F.col("minutes")
            ).otherwise(F.lit(0))
        ).alias("defensive_minutes"),
    ]


def main():
    spark = (
        SparkSession.builder
        .appName("ScoutIQ-MultiSeason-Profiles")
        .master("local[2]")
        .config("spark.sql.shuffle.partitions", "8")
        .getOrCreate()
    )

    spark.sparkContext.setLogLevel("ERROR")

    try:
        files = [
            str(Path(INPUT_ROOT) / f"season={year}" / "events.parquet")
            for year in range(2020, 2026)
        ]

        for path in files:
            assert Path(path).exists(), f"Missing {path}"

        events = spark.read.parquet(*files)

        total = events.count()
        print("Input observations:", total)

        assert total == 87019, "Unexpected input row count"

        # Player-season-position-club profile.
        # Separate clubs when a player transfers mid-season.
        seasonal = (
            events.groupBy(
                "player_id",
                "season",
                "position",
                "team_id",
                "team_name"
            )
            .agg(
                F.first(
                    "player_name", ignorenulls=True
                ).alias("player_name"),
                F.max("age_asof_2025").alias(
                    "age_asof_2025"
                ),
                *aggregates()
            )
        )

        seasonal = add_metrics(seasonal)

        # Player-position career-window profile.
        career = (
            events.groupBy("player_id", "position")
            .agg(
                F.first(
                    "player_name", ignorenulls=True
                ).alias("player_name"),
                F.max("age_asof_2025").alias(
                    "age_asof_2025"
                ),
                F.min("season").alias("first_season"),
                F.max("season").alias("last_season"),
                F.countDistinct("season").alias("seasons_played"),
                F.sort_array(
                    F.collect_set("team_name")
                ).alias("clubs"),
                *aggregates()
            )
        )

        career = add_metrics(career)

        # Identify the player's latest observed club in this
        # position. This is not necessarily their current club.
        latest_window = (
            Window.partitionBy("player_id", "position")
            .orderBy(
                F.col("season").desc(),
                F.col("minutes").desc()
            )
        )

        latest_club = (
            seasonal.withColumn(
                "row_number", F.row_number().over(latest_window)
            )
            .filter(F.col("row_number") == 1)
            .select(
                "player_id",
                "position",
                F.col("team_name").alias("latest_observed_club")
            )
        )

        career = career.join(
            latest_club,
            on=["player_id", "position"],
            how="left"
        )

        seasonal_path = f"{OUTPUT_ROOT}/seasonal"
        career_path = f"{OUTPUT_ROOT}/career-2020-2025"

        seasonal.write.mode("overwrite").parquet(
            seasonal_path
        )
        career.write.mode("overwrite").parquet(
            career_path
        )

        print("Seasonal profile rows:", seasonal.count())
        print("Multi-season profile rows:", career.count())
        print("Seasonal output:", seasonal_path)
        print("Multi-season output:", career_path)

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
