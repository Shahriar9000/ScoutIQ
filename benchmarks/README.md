# ScoutIQ Spark Batch Performance Evaluation

## Objective

Measure end-to-end processing time for different volumes of
historical 2025 MLS player-match observations.

## Environment

- Ubuntu on WSL2
- Python 3.11
- PySpark 3.5.3
- Delta Lake 3.2.1
- Local Spark execution
- Fresh Delta output directory for each workload

## Results

| Input records | Pipeline time (s) | Wall time (s) | Throughput (records/s) |
|---:|---:|---:|---:|
| 100 | 49.30 | 62.79 | 2.03 |
| 2,100 | 48.89 | 63.63 | 42.95 |
| 16,604 | 50.15 | 65.19 | 331.09 |

Throughput = input records / pipeline elapsed seconds.

## Findings

Processing 16,604 records required only 2.40 additional seconds
of wall time compared with processing 100 records.

This suggests that fixed Spark startup and pipeline overhead
dominated runtime for the tested workloads.

Larger batches achieved higher effective throughput because
the fixed overhead was shared across more observations.

## Limitations

- Each workload was executed once.
- The experiments used a single local Spark environment.
- Different input sizes produced different amounts of output.
- These results do not establish performance at larger scales.
- Kafka streaming performance was not measured in this test.

## Conclusion

ScoutIQ successfully processed its full 2025 MLS dataset in
65.19 seconds of wall-clock time.

The experiment demonstrates functional batch scalability over
the tested workload sizes, but more repeated and larger-scale
measurements are required for production capacity planning.
