"""Collect 2025 MLS player statistics in monthly chunks."""

import argparse
import calendar
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from itscalledsoccer.client import AmericanSoccerAnalysis

DATASETS = {
    "player_xg_by_game": "get_player_xgoals",
    "player_xpass_by_game": "get_player_xpass",
    "player_gplus_by_game": "get_player_goals_added",
}

KEYS = ["player_id", "game_id", "team_id"]


def fetch_month(client, method_name, year, month):
    """Fetch game-level observations for one calendar month."""
    last_day = calendar.monthrange(year, month)[1]

    kwargs = {
        "leagues": "mls",
        "start_date": f"{year}-{month:02d}-01",
        "end_date": f"{year}-{month:02d}-{last_day:02d}",
        "split_by_games": True,
    }

    method = getattr(client, method_name)

    for attempt in range(1, 4):
        try:
            result = method(**kwargs)
            df = (
                result.to_pandas()
                if hasattr(result, "to_pandas")
                else pd.DataFrame(result)
            )

            if len(df) >= 10000:
                raise ValueError(
                    f"Month {month} returned {len(df)} rows. "
                    "Reduce the date-range size."
                )

            return df

        except ValueError:
            raise

        except Exception as exc:
            print(f"Attempt {attempt} failed: {exc}", flush=True)

            if attempt == 3:
                raise

            time.sleep(2 * attempt)


def collect(year, source):
    client = AmericanSoccerAnalysis()

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = source.parent / f"ingested_at={timestamp}"
    target.mkdir(parents=True, exist_ok=False)

    # Copy the metadata files from our successful collection.
    for filename in ["players.parquet", "teams.parquet", "games.parquet"]:
        shutil.copy2(source / filename, target / filename)

    for dataset_name, method_name in DATASETS.items():
        print(f"\n=== Collecting {dataset_name} ===", flush=True)

        frames = []

        for month in range(1, 13):
            df = fetch_month(client, method_name, year, month)

            print(
                f"Month {month:02d}: {len(df):,} rows",
                flush=True,
            )

            if not df.empty:
                frames.append(df)

        if not frames:
            raise RuntimeError(f"No data returned for {dataset_name}")

        combined = pd.concat(frames, ignore_index=True)

        missing = set(KEYS) - set(combined.columns)
        if missing:
            raise RuntimeError(
                f"{dataset_name} missing keys: {sorted(missing)}"
            )

        before = len(combined)
        duplicates = combined.duplicated(subset=KEYS).sum()

        if duplicates:
            print(f"Removing {duplicates:,} duplicate keys")

        combined = combined.drop_duplicates(subset=KEYS)

        # Keep only games from our verified 2025 game list.
        games = pd.read_parquet(source / "games.parquet")
        valid_games = set(games["game_id"])

        combined = combined[
            combined["game_id"].isin(valid_games)
        ].copy()

        output = target / f"{dataset_name}.parquet"
        combined.to_parquet(output, index=False)

        print(f"Downloaded rows: {before:,}")
        print(f"Duplicate keys: {duplicates:,}")
        print(f"Final valid rows: {len(combined):,}")
        print(f"Unique games: {combined['game_id'].nunique()}")
        print(f"Saved: {output}", flush=True)

    print(f"\nComplete snapshot: {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, default=2025)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()

    collect(args.year, args.source)
