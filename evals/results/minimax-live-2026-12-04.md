# Eval results (minimax live)

Measured: **2026-12-04** · model: **MiniMax-M3.1-Flash** · base: `https://api.minimax.io/v1`

| Metric | Value |
| --- | ---: |
| Cases | 55 |
| Exact match | 53 (96.36%) |
| Macro field accuracy | 99.60% |
| Faults injected | 0 |
| API errors | 0 |
| Attempts | All cases succeeded on first attempt |
| Latency p50 (ms) | 2455 |
| Latency p95 (ms) | 5964 |
| Prompt tokens (sum) | 33,910 |
| Completion tokens (sum) | 12,978 |
| Total tokens (sum) | 46,888 |

## Field-level accuracy

| Field | Accuracy |
| --- | ---: |
| attributes | 100.0% |
| brand | 100.0% |
| category | 100.0% |
| dimensions | 98.2% (54/55) |
| price | 100.0% |
| sku | 100.0% |
| title | 98.2% (54/55) |
| variants | 100.0% |
| weight | 100.0% |

## Failures (honest misses)

- **case_014** — Title: model returned `Series 14 Premium Item` without the `Lumen Desk Co` brand prefix (gold: `Lumen Desk Co Series 14 Premium Item`).
- **case_054** — Dimensions: model swapped length and width (pred 39×11×16 cm vs gold 11×39×16 cm).