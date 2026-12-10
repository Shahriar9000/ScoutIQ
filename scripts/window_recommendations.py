"""Generate team-fit recommendations for a selected MLS season window."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


INPUT = Path("data/multi-season-lake/seasonal")
OUTPUT = Path("data/multi-season-lake/window-recommendations")

FEATURES = [
    "xg90",
    "shots90",
    "passes90",
    "pass_completion_pct",
    "passing_above_expected_pp",
]

def apply_recency_weights(rows, end_year, decay=1.0):
    """
    Apply exponential recency weights.

    decay=1.0: equal weighting
    decay<1.0: newer seasons have greater influence
    """
    if not 0 < decay <= 1.0:
        raise ValueError("Decay must be between 0 and 1.")

    result = rows.copy()

    result["season_weight"] = (
        decay ** (end_year - result["season"])
    )

    return result


def aggregate_profiles(rows, group_columns):
    """Aggregate raw totals and recency-weighted performance."""

    data = rows.copy()

    # Default to equal weighting when no weights are provided.
    if "season_weight" not in data.columns:
        data["season_weight"] = 1.0

    # Multiply all statistical totals by their season weight.
    weighted_fields = [
        "minutes",
        "total_xg",
        "total_shots",
        "pass_attempts",
        "completed_passes",
        "expected_passes",
        "total_interrupting_gplus",
        "defensive_minutes",
    ]

    for field in weighted_fields:
        data[f"weighted_{field}"] = (
            data[field] * data["season_weight"]
        )

    # Retain actual totals for sample-size filtering and display.
    aggregations = {
        "minutes": ("minutes", "sum"),
        "matches": ("matches", "sum"),
        "total_xg": ("total_xg", "sum"),
        "total_shots": ("total_shots", "sum"),
        "pass_attempts": ("pass_attempts", "sum"),
        "completed_passes": ("completed_passes", "sum"),
        "expected_passes": ("expected_passes", "sum"),
        "total_interrupting_gplus": (
            "total_interrupting_gplus", "sum"
        ),
        "defensive_minutes": ("defensive_minutes", "sum"),
    }

    # Add weighted totals as separate columns.
    for field in weighted_fields:
        aggregations[f"weighted_{field}"] = (
            f"weighted_{field}", "sum"
        )

    result = (
        data.groupby(group_columns, dropna=False)
        .agg(**aggregations)
        .reset_index()
    )

    def rate(numerator, denominator, factor=1):
        return (
            numerator.div(denominator.replace(0, np.nan))
            * factor
        )

    # Rates now reflect recency-weighted performance.
    result["xg90"] = rate(
        result["weighted_total_xg"],
        result["weighted_minutes"],
        90,
    )

    result["shots90"] = rate(
        result["weighted_total_shots"],
        result["weighted_minutes"],
        90,
    )

    result["passes90"] = rate(
        result["weighted_pass_attempts"],
        result["weighted_minutes"],
        90,
    )

    result["pass_completion_pct"] = rate(
        result["weighted_completed_passes"],
        result["weighted_pass_attempts"],
        100,
    )

    result["expected_pass_completion_pct"] = rate(
        result["weighted_expected_passes"],
        result["weighted_pass_attempts"],
        100,
    )

    result["passing_above_expected_pp"] = (
        result["pass_completion_pct"]
        - result["expected_pass_completion_pct"]
    )

    result["interrupting_gplus90"] = rate(
        result["weighted_total_interrupting_gplus"],
        result["weighted_defensive_minutes"],
        90,
    )

    return result


def build_recommendations(
    seasonal,
    start_year,
    end_year,
    target_team,
    position,
    min_minutes,
    external_only=False,
    decay=1.0,
):

    window = seasonal.loc[
        seasonal["season"].between(start_year, end_year)
        & seasonal["position"].eq(position)
    ].copy()

    # Weight newer seasons more heavily.
    window = apply_recency_weights(
        window,
        end_year=end_year,
        decay=decay,
    )

    if window.empty:
        raise ValueError("No observations for this season/position.")

    # Benchmark the target club using the same selected years.
    target_rows = window.loc[
        window["team_name"].eq(target_team)
    ]

    if target_rows.empty:
        raise ValueError(
            f"No {position} observations for {target_team} "
            f"from {start_year} to {end_year}."
        )

    target = aggregate_profiles(
        target_rows.assign(benchmark="target"),
        ["benchmark"],
    ).iloc[0]

    # A player may appear for different clubs during the window.
    # Group by player and position to create one candidate profile.
    profiles = aggregate_profiles(
        window,
        ["player_id", "position"],
    )

    # Find each player's latest observed club within this window.
    latest = (
        window.sort_values(
            ["season", "minutes", "team_name"],
            ascending=[False, False, True],
        )
        .drop_duplicates("player_id")
        [[
            "player_id",
            "player_name",
            "team_name",
            "age_asof_2025",
        ]]
        .rename(
            columns={"team_name": "latest_observed_club"}
        )
    )

    profiles = profiles.merge(
        latest,
        on="player_id",
        how="left",
        validate="one_to_one",
    )

    # Exclude players who appeared for the target team
    # in the selected window when building an external shortlist.
    if external_only:
        target_player_ids = set(target_rows["player_id"])
        profiles = profiles[~profiles["player_id"].isin(target_player_ids)].copy()

    # Minimum playing-time and passing-sample requirements.
    eligible = profiles.loc[
        (profiles["minutes"] >= min_minutes)
        & (profiles["pass_attempts"] >= 50)
    ].copy()

    eligible = eligible.dropna(subset=FEATURES)

    if eligible.empty:
        raise ValueError("No eligible candidates. Lower min_minutes.")

    # Robust feature scaling using eligible player distributions.
    # This prevents passes/90 from dominating xG/90 simply
    # because the numerical scales differ.
    spread = (
        eligible[FEATURES].quantile(0.75)
        - eligible[FEATURES].quantile(0.25)
    ).replace(0, np.nan)

    spread = spread.fillna(
        eligible[FEATURES].std().replace(0, np.nan)
    ).fillna(1.0)

    difference = (
        eligible[FEATURES]
        - target[FEATURES].astype(float)
    ) / spread

    distance = np.sqrt(
        (difference.astype(float) ** 2).sum(axis=1)
        / len(FEATURES)
    )

    # Similarity index, NOT probability of transfer success.
    eligible["fit_score"] = 100 / (1 + distance)

    eligible["target_team"] = target_team
    eligible["start_year"] = start_year
    eligible["end_year"] = end_year

    eligible = eligible.sort_values(
        ["fit_score", "minutes"],
        ascending=[False, False],
    ).reset_index(drop=True)

    return eligible


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--start", type=int, default=2023)
    parser.add_argument("--end", type=int, default=2025)
    parser.add_argument(
        "--team",
        default="Vancouver Whitecaps FC",
    )
    parser.add_argument("--position", default="CM")
    parser.add_argument("--min-minutes", type=int, default=900)
    parser.add_argument(
        "--decay",
        type=float,
        default=1.0,
        help="Recency decay factor: 1.0 = equal weighting",
    )
    parser.add_argument("--external-only", action="store_true")

    args = parser.parse_args()

    if not (2020 <= args.start <= args.end <= 2025):
        parser.error("Season window must be within 2020-2025.")

    seasonal = pd.read_parquet(INPUT)

    result = build_recommendations(
        seasonal,
        args.start,
        args.end,
        args.team,
        args.position,
        args.min_minutes,
        external_only=args.external_only,
        decay=args.decay,
    )

    OUTPUT.mkdir(parents=True, exist_ok=True)

    team_slug = "".join(
        char.lower() if char.isalnum() else "-"
        for char in args.team
    ).strip("-")

    mode = "external" if args.external_only else "all"

    decay_label = f"decay-{args.decay:.2f}".replace(".", "p")

    filename = (
        f"{team_slug}-{args.start}-{args.end}-"
        f"{args.position}-{mode}-{decay_label}.parquet"
    )

    output_path = OUTPUT / filename
    result.to_parquet(output_path, index=False)

    print("Eligible player profiles:", len(result))
    print("Target team:", args.team)
    print("Season window:", args.start, "-", args.end)
    print("Recency decay:", args.decay)

    print("\nTOP 10 RECOMMENDATIONS")
    print(
        result[[
            "player_name",
            "latest_observed_club",
            "minutes",
            "pass_completion_pct",
            "xg90",
            "fit_score",
        ]]
        .head(10)
        .round(2)
        .to_string(index=False)
    )

    print("\nSaved:", output_path)


if __name__ == "__main__":
    main()
