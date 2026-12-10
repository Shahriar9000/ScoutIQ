# ScoutIQ — Streaming Validation

## Experiment: Duplicate Event Replay

**Objective:** Verify that replaying historical match observations through Kafka does not inflate player statistics or recommendation results.

**Technology:** Apache Kafka, Spark Structured Streaming, Delta Lake.

**Procedure:**

1. Process 2,100 unique historical MLS player-match observations.
2. Record Bronze, Silver, profile, recommendation, and dashboard row counts.
3. Replay previously processed observations through Kafka.
4. Recheck the resulting datasets.

## Results

| Dataset | Before replay | After replay |
|---|---:|---:|
| Bronze | 2,100 | 2,200 |
| Silver | 2,100 | 2,100 |
| Player profiles | 47 | 47 |
| Recommendations | 375 | 375 |
| Dashboard | 375 | 375 |

## Interpretation

The Bronze layer retained 100 additional replayed events, while the Silver layer remained at 2,100 records. Player profile and recommendation counts were unchanged.

This indicates that duplicate events were prevented from increasing the number of processed player-match observations.

## Limitations

These results demonstrate deduplication behavior for the tested replay. Additional testing of distinct event identifiers, checkpoint recovery, and failure handling is needed before claiming exactly-once processing guarantees.