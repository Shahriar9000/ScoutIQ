
"""Enrich 2020-2025 MLS observations with passing,
player metadata and defensive Goals Added statistics."""

from pathlib import Path
import pandas as pd

RAW_ROOT = Path("data/raw/asa")
OUT_ROOT = Path("data/enriched")
AS_OF_DATE = pd.Timestamp("2025-12-31")


def latest_snapshot(year):
    folder = RAW_ROOT / f"season={year}"
    snapshots = sorted(folder.glob("ingested_at=*"))

    if not snapshots:
        raise FileNotFoundError(
            f"No raw snapshot found for {year}"
        )

    # Choose the newest snapshot with all required files.
    required = [
        "players.parquet",
        "player_xpass_by_game.parquet",
        "player_gplus_by_game.parquet",
    ]

    for snapshot in reversed(snapshots):
        if all((snapshot / name).exists() for name in required):
            return snapshot

    raise FileNotFoundError(
        f"No complete snapshot found for {year}"
    )


def interrupting_metrics(actions):
    """Extract defensive g+ without calling it tackles."""
    if actions is None:
        return pd.Series([None, None])

    try:
        for action in actions:
            if action.get("action_type") == "Interrupting":
                return pd.Series([
                    action.get("goals_added_raw"),
                    action.get("count_actions"),
                ])
    except (TypeError, AttributeError):
        pass

    return pd.Series([None, None])


def process_season(year):
    print(f"\nProcessing {year}")

    input_path = Path(
        "data/events.jsonl" if year == 2025
        else f"data/events-{year}.jsonl"
    )

    if not input_path.exists():
        raise FileNotFoundError(input_path)

    snapshot = latest_snapshot(year)
    print("Snapshot:", snapshot)

    events = pd.read_json(input_path, lines=True)
    original_count = len(events)

    keys = ["player_id", "game_id", "team_id"]

    assert events["event_id"].is_unique
    assert events["season"].eq(year).all()
    assert not events.duplicated(keys).any()

    # Player metadata.
    players = pd.read_parquet(
        snapshot / "players.parquet"
    )

    players = players[
        ["player_id", "birth_date"]
    ].copy()

    players["birth_date"] = pd.to_datetime(
        players["birth_date"], errors="coerce"
    )

    # Prefer non-null birth dates for repeated IDs.
    players = (
        players.sort_values(
            "birth_date", na_position="last"
        )
        .drop_duplicates("player_id")
    )

    events = events.merge(
        players,
        on="player_id",
        how="left",
        validate="many_to_one",
    )

    # Calculate player age as of end of 2025.
    # This is a fixed scouting reference date.
    birth = events["birth_date"]

    events["age_asof_2025"] = (
        AS_OF_DATE.year
        - birth.dt.year
        - (
            (AS_OF_DATE.month < birth.dt.month)
            | (
                (AS_OF_DATE.month == birth.dt.month)
                & (AS_OF_DATE.day < birth.dt.day)
            )
        ).astype("Int64")
    ).astype("Int64")

    events.loc[
        birth.isna(), "age_asof_2025"
    ] = pd.NA

    # Original ASA passing statistics.
    xpass = pd.read_parquet(
        snapshot / "player_xpass_by_game.parquet"
    )

    xpass = xpass[
        keys + [
            "attempted_passes",
            "pass_completion_percentage",
            "xpass_completion_percentage",
        ]
    ].copy()

    assert not xpass.duplicated(keys).any(), (
        f"Duplicate passing keys in {year}"
    )

    events = events.merge(
        xpass,
        on=keys,
        how="left",
        validate="one_to_one",
    )

    # Goals Added action categories.
    gplus = pd.read_parquet(
        snapshot / "player_gplus_by_game.parquet"
    )

    assert not gplus.duplicated(keys).any(), (
        f"Duplicate g+ keys in {year}"
    )

    metrics = gplus["data"].apply(
        interrupting_metrics
    )
    metrics.columns = [
        "interrupting_gplus",
        "interrupting_actions",
    ]

    gplus = pd.concat(
        [gplus[keys], metrics], axis=1
    )

    events = events.merge(
        gplus,
        on=keys,
        how="left",
        validate="one_to_one",
    )

    # Preserve the original normalized observations.
    assert len(events) == original_count
    assert events["event_id"].is_unique

    output_dir = OUT_ROOT / f"season={year}"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "events.parquet"

    # Write Spark-compatible Parquet timestamps.
    events.to_parquet(
        output_path,
        index=False,
        engine="pyarrow",
        coerce_timestamps="us",
        allow_truncated_timestamps=True,
    )

    print("Observations:", len(events))
    print(
        "Age coverage:",
        events["age_asof_2025"].notna().sum()
    )
    print(
        "Passing coverage:",
        events[
            "pass_completion_percentage"
        ].notna().sum()
    )
    print(
        "Defensive g+ coverage:",
        events["interrupting_gplus"].notna().sum()
    )
    print("Saved:", output_path)

    return len(events)


def main():
    total = 0

    for year in range(2020, 2026):
        total += process_season(year)

    assert total == 87019, (
        f"Unexpected observation count: {total}"
    )

    print(
        f"\nSUCCESS: {total:,} enriched observations"
    )


if __name__ == "__main__":
    main()
