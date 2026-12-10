"""ScoutIQ milestone 1: acquire reproducible snapshots of MLS data.

Usage:
    python scripts/collect_mls.py --season 2025
    python scripts/collect_mls.py --season 2025 --out data/raw/asa
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from itscalledsoccer import AmericanSoccerAnalysis

def as_pandas(frame):
    """Convert ASA data to a Parquet-compatible Pandas DataFrame."""
    import pandas as pd

    df = frame.to_pandas() if hasattr(frame, "to_pandas") else frame
    df = df.copy()

    for column in df.columns:
        if df[column].dtype == "object":
            contains_nested_values = df[column].map(
                lambda value: isinstance(value, (list, dict))
            ).any()

            if contains_nested_values:
                df[column] = df[column].map(
                    lambda value: (
                        json.dumps(value)
                        if isinstance(value, (list, dict))
                        else None
                        if value is None or (
                            not isinstance(value, (list, dict))
                            and pd.isna(value)
                        )
                        else str(value)
                    )
                )

    return df


def write_snapshot(label, frame, output_dir, inventory):
    frame = as_pandas(frame)
    path = output_dir / f"{label}.parquet"
    frame.to_parquet(path, index=False)
    print(f"{label}: {len(frame):,} rows, {len(frame.columns)} columns -> {path}")
    inventory[label] = {
        "rows": len(frame),
        "columns": list(frame.columns),
        "file": str(path),
    }


def main():
    parser = argparse.ArgumentParser(description="Collect ASA MLS snapshots")
    parser.add_argument("--season", default="2025", help="MLS season year, e.g. 2025")
    parser.add_argument("--out", default="data/raw/asa", help="Snapshot output directory")
    args = parser.parse_args()

    captured = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = Path(args.out) / f"season={args.season}" / f"ingested_at={captured}"
    out.mkdir(parents=True, exist_ok=True)
    print("Connecting to the American Soccer Analysis API...")
    asa = AmericanSoccerAnalysis()
    inventory = {"season": args.season, "ingested_at_utc": captured, "datasets": {}, "errors": {}}

    # get_games takes 'seasons' (plural); other stats endpoints take 'season_name'.
    datasets = {
        "players": lambda: asa.get_players(leagues="mls"),
        "teams": lambda: asa.get_teams(leagues="mls"),
        "games": lambda: asa.get_games(leagues="mls", season_name=args.season),
        "player_xg_by_game": lambda: asa.get_player_xgoals(
            leagues="mls", season_name=args.season, split_by_games=True, split_by_teams=True
        ),
        "player_xpass_by_game": lambda: asa.get_player_xpass(
            leagues="mls", season_name=args.season, split_by_games=True, split_by_teams=True
        ),
        "player_gplus_by_game": lambda: asa.get_player_goals_added(
            leagues="mls", season_name=args.season, split_by_games=True, split_by_teams=True
        ),
        # "team_xg": lambda: asa.get_team_xgoals(
        #     leagues="mls", season_name=args.season, split_by_teams=True
        # ),
    }

    for name, fetch in datasets.items():
        try:
            print(f"Fetching {name}...")
            write_snapshot(name, fetch(), out, inventory["datasets"])
        except Exception as exc:
            print(f"FAILED {name}: {exc}", file=sys.stderr)
            inventory["errors"][name] = str(exc)

    manifest = out / "manifest.json"
    manifest.write_text(json.dumps(inventory, indent=2, default=str), encoding="utf-8")
    print(f"\nManifest: {manifest}")
    if inventory["errors"]:
        print(f"{len(inventory['errors'])} dataset(s) failed. Inspect manifest.json.", file=sys.stderr)
        sys.exit(1)
    print("Collection complete. Next: inspect keys, nulls, and player-team joins.")


if __name__ == "__main__":
    main()
