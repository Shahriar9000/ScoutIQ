import os
import pandas as pd
import streamlit as st

# 1. Page Configuration
st.set_page_config(page_title="ScoutIQ", layout="wide")


# 2. Data Loading (Cached for performance)
@st.cache_data
def load_dashboard_data(file_path: str) -> pd.DataFrame:
    return pd.read_parquet(file_path)

# 3. Header & Actions
col_title, col_button = st.columns([4, 1], vertical_alignment="center")

with col_title:
    st.title("ScoutIQ | Player discovery")
    st.caption(
        "Statistical role similarity, not a probability of transfer success. "
        "Historical replay is not a live match feed."
    )

with col_button:
    if st.button("Refresh rankings", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

st.divider()

# 4. Load & Validate Data
data_path = os.getenv("SCOUTIQ_DASHBOARD", "data/lake/dashboard")

try:
    df = load_dashboard_data(data_path)
except Exception as e:
    st.warning(f"Run the Spark pipeline first: {e}")
    st.stop()

if df.empty:
    st.warning("No eligible players. Need 450 minutes per player/team/position.")
    st.stop()

# 5. Interactive Filters (Arranged horizontally)
filter_cols = ["source", "season", "target_team", "position"]
ui_columns = st.columns(len(filter_cols))

for idx, col in enumerate(filter_cols):
    with ui_columns[idx]:
        options = sorted(df[col].unique())
        selected_val = st.selectbox(
            label=col.replace("_", " ").title(),
            options=options,
        )
        df = df[df[col] == selected_val]

# 6. Alerts & Visualizations
if "synthetic" in df["source"].values:
    st.warning("⚠️ SYNTHETIC DEMO — not real MLS statistics")

df = df.sort_values("fit_score", ascending=False)

st.subheader("Top Fit Rankings")
st.dataframe(df, hide_index=True, use_container_width=True)

st.subheader("Top 10 Fit Scores")
top_10_chart_data = df.head(10).set_index("player_name")["fit_score"]
st.bar_chart(top_10_chart_data)
