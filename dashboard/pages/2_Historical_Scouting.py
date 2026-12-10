"""Interactive multi-season scouting for ScoutIQ."""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.window_recommendations import (
    aggregate_profiles,
    build_recommendations,
)

CLOUD_PATH = ROOT / "dashboard/data/historical_profiles.parquet"
LOCAL_PATH = ROOT / "data/multi-season-lake/seasonal"

SEASONAL_PATH = (
    CLOUD_PATH if CLOUD_PATH.exists()
    else LOCAL_PATH
)

st.set_page_config(
    page_title="ScoutIQ | Historical Scouting",
    page_icon="⚽",
    layout="wide",
)

st.title("⚽ ScoutIQ — Historical Scouting")
st.caption(
    "MLS player comparisons and tactical team-fit "
    "recommendations, 2020–2025."
)


@st.cache_data(show_spinner=False)
def load_seasonal_profiles():
    return pd.read_parquet(SEASONAL_PATH)


if not SEASONAL_PATH.exists():
    st.error(
        "Historical profiles are unavailable. "
        "Run scripts/build_multiseason_profiles.py first."
    )
    st.stop()

seasonal = load_seasonal_profiles()

# ---------------------------
# Scouting controls
# ---------------------------

st.sidebar.header("Scouting settings")

teams = sorted(seasonal["team_name"].dropna().unique())
positions = sorted(seasonal["position"].dropna().unique())

default_team = (
    "Vancouver Whitecaps FC"
    if "Vancouver Whitecaps FC" in teams
    else teams[0]
)

team = st.sidebar.selectbox(
    "Target club",
    teams,
    index=teams.index(default_team),
)

position = st.sidebar.selectbox(
    "Position",
    positions,
    index=positions.index("CM") if "CM" in positions else 0,
)

start_year, end_year = st.sidebar.select_slider(
    "Historical season window",
    options=list(range(2020, 2026)),
    value=(2023, 2025),
)

min_minutes = st.sidebar.slider(
    "Minimum playing minutes",
    min_value=0,
    max_value=5000,
    value=900,
    step=100,
)

external_only = st.sidebar.checkbox(
    "External candidates only",
    value=True,
    help=(
        "Exclude players who appeared for the target club "
        "during the selected season window."
    ),
)

st.sidebar.divider()
st.sidebar.subheader("Advanced filters")

min_age, max_age = st.sidebar.slider(
    "Age as of December 31, 2025",
    min_value=16,
    max_value=45,
    value=(18, 35),
)

min_completion = st.sidebar.slider(
    "Minimum pass completion (%)",
    min_value=0,
    max_value=100,
    value=70,
)

min_xg90 = st.sidebar.slider(
    "Minimum xG per 90",
    min_value=0.0,
    max_value=1.0,
    value=0.0,
    step=0.01,
)

player_search = st.sidebar.text_input(
    "Search player",
    placeholder="e.g. Robin Lod",
)

min_defensive_gplus90 = st.sidebar.slider(
    "Minimum defensive g+ per 90",
    min_value=-0.10,
    max_value=0.30,
    value=-0.10,
    step=0.01,
    help=(
        "Interrupting Goals Added per 90 minutes. "
        "This measures defensive contribution, "
        "not tackles won."
    ),
)

require_defensive_data = st.sidebar.checkbox(
    "Require defensive data",
    value=False,
    help="Exclude players without recorded defensive g+ statistics.",
)
# ---------------------------
# Dynamic recommendations
# ---------------------------

try:
    recommendations = build_recommendations(
        seasonal=seasonal,
        start_year=start_year,
        end_year=end_year,
        target_team=team,
        position=position,
        min_minutes=min_minutes,
        external_only=external_only,
    )
except ValueError as exc:
    st.warning(str(exc))
    st.stop()

# Filters are applied AFTER calculating fit scores.
# This preserves the original comparison benchmark
# when the user adjusts demographic filters.
filtered = recommendations.loc[
    recommendations["age_asof_2025"].between(
        min_age, max_age
    )
    & recommendations["pass_completion_pct"].ge(
        min_completion
    )
    & recommendations["xg90"].ge(min_xg90)
].copy()

# Preserve players without defensive data unless
# the user explicitly requests defensive filtering.
if require_defensive_data:
    filtered = filtered[
        filtered["interrupting_gplus90"].notna()
    ]

# Apply minimum defensive contribution threshold
# only when the slider is above its default value.
if min_defensive_gplus90 > -0.10:
    filtered = filtered[
        filtered["interrupting_gplus90"].ge(
            min_defensive_gplus90
        )
    ]

if player_search.strip():
    filtered = filtered[
        filtered["player_name"].str.contains(
            player_search.strip(),
            case=False,
            regex=False,
            na=False,
        )
    ]

st.subheader(
    f"{team} — {position} recruitment analysis"
)

st.caption(
    f"MLS {start_year}–{end_year} | "
    f"{'External players' if external_only else 'All players'}"
)

c1, c2, c3 = st.columns(3)

c1.metric(
    "Eligible profiles",
    len(recommendations),
)

c2.metric(
    "After advanced filters",
    len(filtered),
)

c3.metric(
    "Top fit score",
    f"{filtered['fit_score'].max():.1f}"
    if not filtered.empty else "N/A",
)

if filtered.empty:
    st.info("No players match these filters.")
    st.stop()

# ---------------------------
# Ranking table
# ---------------------------

st.subheader("Player recommendations")

display_columns = {
    "player_name": "Player",
    "latest_observed_club": "Latest observed club",
    "age_asof_2025": "Age (2025)",
    "minutes": "Minutes",
    "matches": "Appearances",
    "pass_completion_pct": "Pass completion %",
    "passing_above_expected_pp": "Pass above expected (pp)",
    "xg90": "xG / 90",
    "passes90": "Passes / 90",
    "interrupting_gplus90": "Interrupting g+ / 90",
    "fit_score": "Fit score",
}

display = filtered[
    list(display_columns)
].rename(columns=display_columns)

st.dataframe(
    display.round(2),
    use_container_width=True,
    hide_index=True,
)

st.caption(
    "Fit score measures statistical similarity, not "
    "transfer probability. Scores are calculated for "
    "the selected club, position and season window."
)

# ---------------------------
# Player development trends
# ---------------------------

st.divider()
st.subheader("Player development trends")

options = filtered.sort_values(
    "fit_score", ascending=False
)

player_ids = options["player_id"].tolist()

names = dict(
    zip(options["player_id"], options["player_name"])
)

selected_id = st.selectbox(
    "Select player",
    player_ids,
    format_func=lambda pid: f"{names[pid]} ({pid})",
)

history = seasonal.loc[
    (seasonal["player_id"] == selected_id)
    & (seasonal["position"] == position)
    & seasonal["season"].between(start_year, end_year)
].copy()

if history.empty:
    st.info("No season history available.")
    st.stop()

# Combine club splits within each season.
# Rates must be recomputed from totals.
trends = aggregate_profiles(
    history,
    ["season"],
).sort_values("season")

player_name = names[selected_id]

st.markdown(f"**{player_name} — seasonal performance**")

tab1, tab2, tab3 = st.tabs([
    "Attacking",
    "Passing",
    "Defensive",
])

with tab1:
    st.line_chart(
        trends.set_index("season")[["xg90", "shots90"]]
    )

with tab2:
    st.line_chart(
        trends.set_index("season")[
            ["pass_completion_pct",
             "expected_pass_completion_pct"]
        ]
    )

with tab3:
    st.line_chart(
        trends.set_index("season")[
            ["interrupting_gplus90"]
        ]
    )

st.subheader("Season-by-season statistics")

st.dataframe(
    trends[[
        "season",
        "minutes",
        "matches",
        "xg90",
        "shots90",
        "passes90",
        "pass_completion_pct",
        "passing_above_expected_pp",
        "interrupting_gplus90",
    ]].round(2),
    hide_index=True,
    use_container_width=True,
)

st.caption(
    "Missing defensive g+ observations are not "
    "treated as zero. Historical age uses a fixed "
    "December 31, 2025 evaluation date. "
    "Club affiliations reflect recorded seasons."
)
