
"""ScoutIQ dashboard for MLS player discovery."""

import os
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="ScoutIQ | Player Discovery",
    page_icon="⚽",
    layout="wide",
)

st.title("⚽ ScoutIQ | Player Discovery")
st.caption(
    "Find players whose statistical profiles resemble a target club's "
    "existing players. Fit scores are similarity measures, not predictions "
    "of transfer success."
)


@st.cache_data
def load_recommendations(path: str) -> pd.DataFrame:
    """Load the Spark-generated recommendation dataset."""
    return pd.read_parquet(path)

#This preserves local development support while allowing the deployed app to read the packaged Parquet file.
data_path = os.getenv("SCOUTIQ_DASHBOARD")
if not data_path:
    if Path("dashboard/data/recommendations.parquet").exists():
        data_path = "dashboard/data/recommendations.parquet"
    else:
        data_path = "data/mls-lake/dashboard"


if not Path(data_path).exists():
    st.error(f"Dashboard data not found: {data_path}")
    st.stop()

if st.button("🔄 Refresh rankings"):
    load_recommendations.clear()
    st.rerun()

df = load_recommendations(data_path)

if df.empty:
    st.warning("No recommendation data is available.")
    st.stop()

# Filters
col1, col2, col3, col4 = st.columns(4)

with col1:
    source = st.selectbox(
        "Data source",
        sorted(df["source"].dropna().unique()),
    )

source_df = df[df["source"] == source]

with col2:
    season = st.selectbox(
        "Season",
        sorted(source_df["season"].dropna().unique(), reverse=True),
    )

season_df = source_df[source_df["season"] == season]

teams = sorted(season_df["target_team"].dropna().unique())

with col3:
    default_team = (
        teams.index("Vancouver Whitecaps FC")
        if "Vancouver Whitecaps FC" in teams
        else 0
    )
    team = st.selectbox(
        "Target team",
        teams,
        index=default_team,
    )

team_df = season_df[season_df["target_team"] == team]

with col4:
    positions = sorted(team_df["position"].dropna().unique())
    default_position = (
        positions.index("CM") if "CM" in positions else 0
    )
    position = st.selectbox(
        "Position",
        positions,
        index=default_position,
    )

st.divider()

filter_col1, filter_col2 = st.columns(2)

with filter_col1:
    min_minutes = st.slider(
        "Minimum minutes played",
        min_value=0,
        max_value=3000,
        value=900,
        step=100,
    )

with filter_col2:
    external_only = st.checkbox(
        "Show external recruitment candidates only",
        value=True,
    )

# Apply ALL filters to a single dataframe.
filtered = team_df[
    (team_df["position"] == position)
    & (team_df["minutes"] >= min_minutes)
].copy()

if external_only:
    filtered = filtered[filtered["team_name"] != team]

filtered = filtered.sort_values(
    ["fit_score", "minutes"],
    ascending=[False, False],
).reset_index(drop=True)

st.subheader(f"Player Recommendations for {team}")

if filtered.empty:
    st.warning("No players match the selected filters.")
    st.stop()

# Summary metrics
m1, m2, m3 = st.columns(3)

m1.metric("Eligible players", f"{len(filtered):,}")
m2.metric("Highest fit score", f"{filtered['fit_score'].max():.2f}")
m3.metric(
    "Average playing minutes",
    f"{filtered['minutes'].mean():,.0f}",
)

# Prepare a readable scouting table.
display = filtered[
    [
        "player_name",
        "team_name",
        "position",
        "minutes",
        "matches",
        "fit_score",
        "xg90",
        "shots90",
        "passes90",
        "pass_rate",
        "pass_above_expected",
    ]
].copy()

display["pass_rate"] *= 100
display["pass_above_expected"] *= 100

display.columns = [
    "Player",
    "Club",
    "Position",
    "Minutes",
    "Matches",
    "Fit Score",
    "xG / 90",
    "Shots / 90",
    "Passes / 90",
    "Pass Completion (%)",
    "Passing Above Expected (pp)",
]

st.subheader("Top Fit Rankings")

st.dataframe(
    display.head(20),
    width="stretch",
    hide_index=True,
    column_config={
        "Fit Score": st.column_config.NumberColumn(
            format="%.2f"
        ),
        "xG / 90": st.column_config.NumberColumn(
            format="%.3f"
        ),
        "Shots / 90": st.column_config.NumberColumn(
            format="%.2f"
        ),
        "Passes / 90": st.column_config.NumberColumn(
            format="%.2f"
        ),
        "Pass Completion (%)": st.column_config.NumberColumn(
            format="%.1f%%"
        ),
        "Passing Above Expected (pp)": (
            st.column_config.NumberColumn(format="%.2f")
        ),
    },
)

# Chart comes from the exact same filtered ranking.
top10 = filtered.head(10).copy()

st.subheader("Top 10 Fit Scores")

chart_data = (
    top10[["player_name", "fit_score"]]
    .set_index("player_name")
    .rename(columns={"fit_score": "Fit Score"})
)

st.bar_chart(chart_data, width="stretch")

# Individual player information
st.subheader("Player Comparison")

available_players = display["Player"].tolist()

selected_players = st.multiselect(
    "Select players to compare",
    options=available_players,
    default=available_players[:2],
    max_selections=4,
)


if selected_players:
    comparison = display[
        display["Player"].isin(selected_players)
    ].copy()

    # Format numeric values for a readable comparison table.
    numeric_columns = comparison.select_dtypes(
        include="number"
    ).columns

    for column in numeric_columns:
        if column in ["Minutes", "Matches"]:
            comparison[column] = comparison[column].map(
                lambda value: f"{value:,.0f}"
            )
        else:
            comparison[column] = comparison[column].map(
                lambda value: f"{value:.2f}"
            )

    # Transpose after converting values to display strings.
    comparison = comparison.set_index("Player").T

    comparison = comparison.astype(str)

    st.dataframe(
        comparison,
        width="stretch",
    )


with st.expander("About the recommendation methodology"):
    st.markdown(
        """
        ScoutIQ uses per-90 performance metrics and passing statistics
        to compare players with a target team's position-specific
        statistical profile.

        **Important limitations:**
        - Similarity does not guarantee tactical suitability.
        - The score is not a transfer-success probability.
        - Players with limited minutes may have unstable statistics.
        - Historical match replay is not a live-data feed.
        """
    )

st.caption("Data source: American Soccer Analysis | 2025 MLS")