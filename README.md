# ⚽ ScoutIQ — Football Scouting & Player Recommendation Platform

**A data engineering and football analytics project built using Apache Kafka, Apache Spark, Delta Lake, AWS S3, Python, and Streamlit.**

**[Live Dashboard](https://scoutiq-mls.streamlit.app/)** | **[GitHub Repository](https://github.com/Shahriar9000/ScoutIQ)**

## Overview

ScoutIQ is an end-to-end football data engineering platform designed to identify players whose statistical profiles resemble the playing characteristics of a target Major League Soccer (MLS) club.

The platform uses real historical match data from American Soccer Analysis (ASA), processes observations through batch and streaming pipelines, and generates explainable player-to-club similarity recommendations.

The initial scouting use case focuses on identifying midfielders who statistically resemble players at Vancouver Whitecaps FC.

The public dashboard uses a precomputed historical dataset. Streaming functionality is demonstrated separately by replaying historical observations through Kafka.

## Technology Stack

| Layer | Technologies |
|---|---|
| Data ingestion | Python, American Soccer Analysis API |
| Event streaming | Apache Kafka |
| Distributed processing | PySpark, Spark Structured Streaming |
| Data lake | Delta Lake, AWS S3 |
| Analytics | Pandas, statistical similarity scoring |
| Visualization | Streamlit |
| Testing | Pytest, GitHub Actions |
| Development | Git, GitHub, Docker, Ubuntu WSL2 |

## System Architecture

```text
American Soccer Analysis API
             |
             v
       Python Ingestion
             |
       +-----+------+
       |            |
       v            v
  Raw Parquet   Historical JSONL
       |            |
       |            v
       |       Kafka Producer
       |            |
       |            v
       |     Kafka (3 partitions)
       |            |
       |            v
       |     Spark Structured
       |        Streaming
       |            |
       +-----+------+
             |
             v
        Delta Lake
       Bronze / Silver
             |
             v
       Player Profiles
             |
             v
     Team-Fit Recommendations
             |
       +-----+------+
       |            |
       v            v
     AWS S3    Published Parquet
                    |
                    v
              Streamlit Cloud
```

The batch pipeline and streaming pipeline are implemented locally. S3 is used for validated storage and published data artifacts. The public dashboard is hosted separately using a precomputed Parquet snapshot.

## Dataset

Data source: American Soccer Analysis, 2025 MLS historical player statistics.

Validated normalized dataset:

- 16,604 player-match observations
- Player identifiers, clubs, matches, minutes and positions
- Expected goals (xG), shot statistics and passing statistics
- Goals Added data collected in the raw snapshot but not included in the baseline similarity scoring

The full-season batch pipeline generated 20,357 player-to-team-position recommendation rows.

## Recommendation Methodology

ScoutIQ compares player statistical profiles with position-specific profiles for the target club.

Features include:

- Expected goals per 90 minutes
- Shots per 90 minutes
- Passes per 90 minutes
- Pass completion rate
- Passing performance relative to expected completion

The current implementation uses normalized feature distances to calculate statistical similarity.

**A higher fit score represents greater similarity, not a probability of transfer success.**

The model is a baseline scouting tool. It does not yet include comprehensive defensive, physical, financial, contractual or tactical information.

## Streaming Validation

Historical MLS observations were published to Kafka and processed through Spark Structured Streaming.

| Metric | Verified result |
|---|---:|
| Unique observations processed | 2,100 |
| Eligible player profiles | 47 |
| Recommendation rows | 375 |
| Kafka partitions | 3 |

A duplicate-event replay experiment confirmed that Silver remained at 2,100 rows while Bronze increased from 2,100 to 2,200 rows.

This demonstrates deduplication behavior for the tested scenario, but not a complete exactly-once processing guarantee.

## Batch Performance Benchmarks

Measured using local Spark on Ubuntu WSL2.

| Input records | Pipeline time | Wall time | Effective pipeline throughput |
|---:|---:|---:|---:|
| 100 | 49.30 s | 62.79 s | 2.03 records/s |
| 2,100 | 48.89 s | 63.63 s | 42.95 records/s |
| 16,604 | 50.15 s | 65.19 s | 331.09 records/s |

The results suggest that fixed Spark and pipeline overhead dominates execution time for these workload sizes.

Each configuration was run once; results are baseline observations rather than production capacity guarantees.

## AWS S3 Integration

ScoutIQ stores three categories of data in a private, SSE-S3-encrypted bucket in `us-west-2`:

1. Raw ASA Parquet snapshots.
2. Normalized historical JSONL observations.
3. Published recommendation Parquet outputs.

The initial upload stored 11 objects totaling 7.6 MiB.

The normalized dataset was downloaded again, and its SHA-256 checksum matched the original local file exactly.

AWS S3 storage is verified. Managed cloud Spark or Kafka execution has not yet been deployed.

## Local Setup

Prerequisites: Python 3.11, Java 17, Docker with Compose, and Git.

```bash
git clone https://github.com/Shahriar9000/ScoutIQ.git
cd ScoutIQ

python3.11 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
python -m pytest -q
```

### Synthetic demonstration

```bash
python scripts/demo_data.py

python scripts/pipeline.py batch \
  --input data/demo.jsonl \
  --root data/demo-lake

SCOUTIQ_DASHBOARD=data/demo-lake/dashboard \
  streamlit run dashboard/app.py
```

### Real historical data

```bash
python scripts/collect_mls_chunked.py --help
python scripts/normalize.py --help
python scripts/pipeline.py --help
```

Use the help output to select the appropriate source snapshot, season and output paths.

### Kafka streaming demonstration

```bash
docker compose up -d

python scripts/pipeline.py stream \
  --root data/stream-lake
```

Publish records from a second activated terminal using `scripts/produce.py`. See the streaming documentation and existing pipeline commands for topic creation, replay arguments and checkpoint reuse.

Do not run multiple streaming writers against the same output lake simultaneously.

## Interactive Dashboard

The Streamlit interface provides:

- Target team selection
- Position selection
- Minimum playing-time filtering
- External recruitment candidate filtering
- Top-fit rankings
- Player comparison
- Visualized similarity scores

**Public dashboard:** https://scoutiq-mls.streamlit.app/

This deployment is based on a static historical recommendation snapshot, not a live data feed.

## Automated Quality Checks

GitHub Actions executes Python syntax checks and Pytest on repository changes.

Data-quality tests validate required fields, identifier uniqueness and basic statistical consistency.

The dataset investigation also identified 12 observations exceeding 130 recorded minutes, all associated with one match. These were flagged for investigation rather than silently removed.

## Limitations and Future Work

- Historical replay is not real-time provider ingestion.
- The baseline similarity score is not validated against actual recruitment outcomes.
- Data preparation and incremental recommendations require further scalability improvements.
- Performance experiments are limited to one local environment and single runs.
- Production monitoring, authentication and managed streaming deployment remain future work.
- Data-provider usage and redistribution permissions must be respected.

Planned improvements include incremental Delta Lake MERGE operations, automated source updates, richer role-specific scouting features, model evaluation, and managed deployment.

## Project Context

Developed as an individual final project for **CMPT 732 — Big Data Lab, Simon Fraser University, Fall 2026**.

**Author:** Shahriar Arefin

This project is intended as a reproducible data engineering and football analytics portfolio demonstration.