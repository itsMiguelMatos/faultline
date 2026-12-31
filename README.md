# Faultline

**One slow request. Five services. Which part of the request actually got slower?**

Faultline compares two sets of distributed traces, reconstructs their span trees, and ranks service-level regressions by exclusive execution time. The HTML incident report includes a waterfall of the slowest request, so the evidence behind the ranking remains visible.

![Synthetic incident: measured latency and service regression](docs/evidence.svg)

[Incident report](docs/incident.html) · [Raw findings](docs/incident.json) · [Test suite](tests/test_core.py)

[Engineering code review](docs/code-review.md) · [Regression tests](tests/test_review_regressions.py)

## The incident

A checkout endpoint starts exceeding its latency budget. Both the API and payment service report longer inclusive durations. Blaming all three components would be misleading: the payment service is waiting on PostgreSQL.

In a reproducible synthetic incident, Faultline processed 120 baseline traces and 120 incident traces:

| Signal | Baseline | Incident |
| :--- | ---: | ---: |
| Root request p95 | 79 ms | 219 ms |
| Median PostgreSQL exclusive-time change | | +141 ms |
| Other service median exclusive-time changes | | 0 ms |

The example deliberately injects a database delay; it is not a production outage or a performance benchmark.

## Run locally

Python 3.10+; no packages or network access required.

```sh
python faultline.py --demo --output report.json
python -m unittest discover -s tests -v
```

Open the generated `report.html` in any browser. To analyze different captures:

```sh
python faultline.py baseline.jsonl incident.jsonl --output report.json
```

A line in either capture is a single span, with elapsed times in milliseconds on one aligned clock.

```json
{"trace":"req-42","id":"postgres","parent":"payment","service":"postgres","start_ms":28,"end_ms":62,"error":false}
```

Each trace requires one root (parent null), unique span IDs, existing parents and nested intervals.

## Why exclusive time?

A parent runs for 100 ms. One child takes 60 ms, another takes 50 ms. They overlap for 30 ms. Subtracting both durations would give negative self-time.

| Operation | Duration |
| :--- | ---: |
| Parent wall-clock time | 100 ms |
| Union of child intervals | 80 ms |
| Exclusive time | 20 ms |

Faultline sorts child intervals and merges overlaps before subtracting their union. It then sums exclusive time per service **within a trace** and compares medians among traces that contain that service. An absent service is reported rather than assigned zero.

```mermaid
flowchart TD
  A[JSONL spans] --> B[Validate trace tree]
  B --> C[Merge child intervals]
  C --> D[Per-service distributions]
  D --> E[Compare baseline and incident]
  E --> F[JSON and HTML evidence]
```

The trace traversal is iterative. Sorting child spans costs at most O(n log n) per trace. The current loader holds input in memory; for sampling-heavy telemetry pipelines, a streaming partitioner would be a sensible next extension.

## Failure cases

| Case | Behavior |
| :--- | :--- |
| Duplicate span ID | Reject trace |
| Missing parent or out-of-parent interval | Reject trace |
| Disconnected cycle | Reject trace |
| Concurrent child calls | Merge overlapping intervals |
| Service absent from one cohort | Mark comparison unavailable |

The algorithm assumes synchronous nested spans with aligned clocks. It does not model asynchronous links, causal dependency graphs, clock skew or network retransmission. A service ranking is evidence for investigation, not a causal proof. The report uses nearest-rank percentiles and median exclusive time, which may hide changes in tail-only latency.

## Source layout

- `faultline.py`: loader, validation, attribution and CLI.
- `report.py`: self-contained HTML report renderer.
- `tests/`: deterministic tests for overlapping children, invalid trees and the injected incident.
- `docs/`: evidence generated from the demo.

MIT licensed. Developed as a local, reproducible engineering tool.
