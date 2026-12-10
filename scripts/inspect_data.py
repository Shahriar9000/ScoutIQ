"""Inspect raw ASA snapshots for missing values, duplicate records, and schemas.
Usage: python scripts/inspect_data.py --dir data/raw/asa/season=2025/ingested_at=...
"""
import argparse
from pathlib import Path
import pandas as pd
import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", required=True, type=Path, help="Snapshot directory")
    args = parser.parse_args()
    files = sorted(args.dir.glob("*.parquet"))
    if not files:
        raise SystemExit(f"No Parquet files in {args.dir}")
    for path in files:
        df = pd.read_parquet(path)
        print(f"\n=== {path.name} ===")
        print(f"Rows: {len(df):,}; Columns: {len(df.columns)}")
        print("Columns:", ", ".join(df.columns))
        print("Missing values (top 10):")
        print(df.isna().sum().sort_values(ascending=False).head(10).to_string())
                
        # Use scalar identifier columns for duplicate detection.
        # Nested arrays cannot be hashed directly by Pandas.
        if "player_id" in df.columns and "game_id" in df.columns:
            keys = ["player_id", "game_id"]
            if "team_id" in df.columns:
                keys.append("team_id")
        elif "game_id" in df.columns:
            keys = ["game_id"]
        elif "player_id" in df.columns:
            keys = ["player_id"]
        elif "team_id" in df.columns:
            keys = ["team_id"]
        else:
            keys = [
                column
                for column in df.columns
                if not df[column].map(
                    lambda value: isinstance(value, (list, dict, np.ndarray))
                ).any()
            ]

        if keys:
            duplicate_count = df.duplicated(subset=keys).sum()
            print(f"Duplicate keys ({', '.join(keys)}): {duplicate_count:,}")
        else:
            print("Duplicate check skipped: no scalar columns available.")

        print(df.head(2).to_string(index=False, max_cols=12))

if __name__ == "__main__":
    main()
