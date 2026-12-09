"""Inspect raw ASA snapshots for missing values, duplicate records, and schemas.
Usage: python scripts/inspect_data.py --dir data/raw/asa/season=2025/ingested_at=...
"""
import argparse
from pathlib import Path
import pandas as pd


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
        print(f"Exact duplicate rows: {df.duplicated().sum():,}")
        print(df.head(2).to_string(index=False, max_cols=12))

if __name__ == "__main__":
    main()
