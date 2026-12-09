# ScoutIQ
MLS statistical role-fit scouting, with batch and replay streaming. This is a course prototype, not a validated recruitment model or live feed.

## Setup (Windows: use WSL2 Ubuntu with Docker Desktop WSL integration; macOS/Linux also work)
Install Git, Python 3.11, Java 17, Docker with Compose. Verify `git --version`, `python3.11 --version`, `java -version`, `docker compose version`. Allow Maven downloads on first Spark launch. From repository root:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

## 1. Smoke test with synthetic data
```bash
python scripts/demo_data.py
python scripts/pipeline.py batch --input data/demo.jsonl --root data/demo-lake
SCOUTIQ_DASHBOARD=data/demo-lake/dashboard streamlit run dashboard/app.py
```
Open http://localhost:8501. Stop with Ctrl+C. Synthetic data is clearly labeled and must not be used for football conclusions.

## 2. Real data
```bash
python scripts/collect_mls.py --season 2025
```
Find the timestamped directory printed by the collector. Inspect manifest.json; optional g+ or team endpoint failures do not block the xG/xPass pipeline if players, teams, games, xG and xPass succeeded. Replace SNAPSHOT below with that exact directory.
```bash
python scripts/inspect_data.py --dir SNAPSHOT
python scripts/normalize.py --snapshot SNAPSHOT --season 2025
python scripts/pipeline.py batch --input data/events.jsonl
streamlit run dashboard/app.py
```
The adapter checks source column aliases and unique keys; if it fails, inspect the actual columns and adjust the mapping rather than inventing missing values. The API client docs use `seasons` for get_games and `season_name` for statistics. Raw g+ is collected but not scored in this baseline. Normalization currently uses pandas for source adaptation; the Spark processing layer is distributed. For very large raw snapshots, migrate normalization to Spark.

## 3. Streaming demonstration (fresh demo lake)
```bash
docker compose up -d
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --if-not-exists --topic player-match-stats --partitions 3 --replication-factor 1
python scripts/produce.py --input data/demo.jsonl --limit 120 --delay 0
python scripts/pipeline.py stream --root data/stream-lake --available-now
SCOUTIQ_DASHBOARD=data/stream-lake/dashboard streamlit run dashboard/app.py
```
In a second activated terminal publish the remaining records and rerun the available-now consumer with the same checkpoint:
```bash
python scripts/produce.py --input data/demo.jsonl --skip 120 --delay 0
python scripts/pipeline.py stream --root data/stream-lake --available-now
```
Refresh dashboard. Publish the same second half again and rerun to test deduplication. Silver should still contain 240 unique IDs; Bronze can contain repeated observations. For continuous processing omit `--available-now`; stop with Ctrl+C. Use a fresh Kafka topic/broker state and lake for independent experiments. Never run two writers on the same lake concurrently. To use real replay, substitute data/events.jsonl and use a separate lake and clean broker state. Historical replay is not a live feed.

## 4. AWS S3 and Databricks
See docs/cloud.md. Local pipeline is the default; cloud runtime has not been validated.

## 5. Git and evaluation
See docs/git.md and docs/evaluation.md. Do not commit credentials, raw datasets or generated outputs. Review course AI disclosure requirements and document assistance accurately.

## Sources
ASA Python API: https://american-soccer-analysis.github.io/itscalledsoccer/reference/ . Check provider terms before redistribution. No live API is included.
