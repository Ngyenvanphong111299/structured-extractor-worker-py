# structured-extractor-worker-py

Portfolio demonstration of a Python **FastAPI** worker that turns messy e-commerce product text (supplier listings, forwarded emails, scraped pages) into **validated, structured product records** using a large language model (LLM). The design is inspired by a separate TypeScript structured-extractor project; this repository is **not** a production deployment and has **no end users**.

## What it does

- **Synchronous extraction**: `POST /extract` runs extraction inline and returns a typed `ProductRecord`.
- **Background jobs**: `POST /jobs` enqueues work; `GET /jobs/{id}` polls status. Jobs are processed by an in-process `asyncio` worker.
- **Persistence**: SQLite by default (`./data/jobs.db`); optional PostgreSQL via `DATABASE_URL`.
- **LLM providers**: deterministic **mock** (offline) and **MiniMax** (OpenAI-compatible API, key from environment only).
- **Evals**: 55 synthetic cases with gold JSON (fictional brands only), field-level and exact-match scoring, fault injection.

## Architecture

```mermaid
flowchart LR
  Client --> API[FastAPI]
  API --> Sync[ExtractionService]
  API --> Queue[BackgroundJobQueue]
  Queue --> Sync
  Sync --> LLM[LLM adapter]
  Sync --> Pydantic[Pydantic v2 validation]
  Queue --> DB[(SQLite / Postgres)]
  API --> Metrics[/metrics counters]
```

### Design decisions

| Topic | Choice | Rationale |
| --- | --- | --- |
| Schema | Pydantic v2 `ProductRecord` | Validation at the boundary; clear JSON schema for the LLM |
| LLM errors | Tenacity exponential backoff + jitter | Handles 429/5xx without custom sleep loops |
| Retry budget | 3 validation attempts × 3 transport retries each | Documented in `extraction/service.py` module docstring |
| Eval gold | Color/Material in `attributes`; variants name-only | Matches prompt rules; variant `attributes` not scored |
| Invalid JSON | Repair re-prompt with validation errors | Improves structured output without silent failures |
| Jobs | In-process queue + SQLAlchemy | Simple portfolio scope; Postgres-ready URL |
| Logging | `structlog` JSON | One line per attempt with `request_id`, `prompt_version`, latency, tokens |
| Eval mock | Heuristic mock LLM | Reproducible CI without network or API keys |

## Quick start

### Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) (recommended) or pip

### Local (uv)

```bash
cp .env.example .env
uv sync --all-extras
uv run uvicorn structured_extractor.main:app --reload --port 8000
```

### Local (pip)

```bash
cp .env.example .env
python3.12 -m pip install -e ".[dev]"
make run
```

### Docker

```bash
docker build -t structured-extractor-worker:latest .
docker run --rm -p 8000:8000 -e LLM_PROVIDER=mock structured-extractor-worker:latest
```

### Example request

```bash
curl -s http://localhost:8000/extract \
  -H 'Content-Type: application/json' \
  -d '{"text":"Product: Orbit ANC Headphones\nBrand: Orbit Sound Lab\nPrice: $99\nSKU: ORB-100"}' | jq .
```

## Configuration

See `.env.example`. Important variables:

| Variable | Description |
| --- | --- |
| `LLM_PROVIDER` | `mock` (default) or `minimax` |
| `MINIMAX_API_KEY` | Required for live MiniMax calls; never commit |
| `MINIMAX_BASE_URL` | Default `https://api.minimax.io/v1` |
| `MINIMAX_MODEL` | Default `MiniMax-M3.1-Flash` |
| `DATABASE_URL` | Optional; defaults to SQLite file under `./data/` |

## Development

```bash
make install    # uv sync or pip install -e ".[dev]"
make lint
make typecheck
make test
make eval-mock  # offline eval + fault injection
```

### Live MiniMax eval

```bash
export MINIMAX_API_KEY='your-key-here'
export MINIMAX_BASE_URL='https://api.minimax.io/v1'      # optional override
export MINIMAX_MODEL='MiniMax-M3.1-Flash'                 # optional override
make eval-minimax
```

Results are written to `evals/results/latest-minimax.json` and `.md` (gitignored). The runner reports exact-match accuracy, field scores, latency p50/p95, and token sums.

## Results

This section documents **measured** evaluation outcomes only (no extrapolated production metrics). Committed artifacts: `evals/results/minimax-live-2026-12-04.json` (v2 live) and `evals/results/latest-mock.json` (mock).

### Methodology

| Item | Detail |
| --- | --- |
| Live model | [MiniMax-M3.1-Flash](https://api.minimax.io/v1) via OpenAI-compatible `chat/completions` (`response_format: json_object`) |
| Live run date | 2026-12-04 |
| Dataset | **55** synthetic supplier-style texts with **fictional brands** only (`evals/cases/gold.jsonl`) |
| Scoring | **Exact match** (full `ProductRecord` equality after normalization) plus **field-level** accuracy per column |
| Gold rules | `Color` / `Material` lines → product `attributes` (lowercase keys). Color is an **attribute**, not a variant. Named `Variant:` lines → `variants` list (size encoded in `name`; variant `attributes` not scored). |
| Mock (`make eval-mock`) | Deterministic heuristic LLM; **fault injection** on the first 12 cases (4 modes × 3): broken JSON, missing required fields, HTTP 429, and timeout. Exercises repair re-prompts and transport retries **offline** in CI. |
| Live (`make eval-minimax`) | **No** fault injection; records latency p50/p95 and token sums from the official runner. |

Macro field accuracy is the unweighted mean of the nine per-field scores (title, brand, sku, price, variants, attributes, dimensions, weight, category).

### Version history (live MiniMax)

#### v1 — unfair gold baseline (2026-12-04, pre-fix)

| Metric | Value |
| --- | ---: |
| Exact match | 0 / 55 (0%) |
| Macro field accuracy | 85.45% |
| Attributes field | 0% |
| Variants field | 69.09% |
| Latency p50 / p95 (ms) | 3315 / 6908 |
| Total tokens | 44,212 |
| API errors | 0 |

**Root cause (eval harness, not model quality):** Gold JSON omitted `Color` / `Material` from `attributes`, while the model correctly extracted them. Several cases labeled `Color: Midnight` as a **variant** in model output although gold had **no** variants — the prompt did not state that color belongs in attributes. Title, brand, sku, price, dimensions, weight, and category were already at 100% field accuracy in this run.

**What we fixed before v2:** Gold `attributes`, explicit color-vs-variant prompt rules, `asyncio.wait_for` deadlines, JSON object extraction from prose, Prometheus `text/plain` metrics, and fair variant scoring (name/sku/price only).

#### v2 — current live snapshot (2026-12-04, post-fix)

| Metric | Value |
| --- | ---: |
| Exact match | 53 / 55 (**96.36%**) |
| Macro field accuracy | **99.60%** |
| Latency p50 / p95 (ms) | 2455 / 5964 |
| Tokens (prompt + completion = total) | 33,910 + 12,978 = **46,888** |
| API errors | **0** |
| Attempts | All **55** cases succeeded on the **first** extraction attempt |

##### v2 per-field accuracy

| Field | Correct | Accuracy |
| --- | ---: | ---: |
| brand | 55 / 55 | 100% |
| sku | 55 / 55 | 100% |
| price | 55 / 55 | 100% |
| variants | 55 / 55 | 100% |
| attributes | 55 / 55 | 100% |
| weight | 55 / 55 | 100% |
| category | 55 / 55 | 100% |
| title | 54 / 55 | 98.18% |
| dimensions | 54 / 55 | 98.18% |

### Mock eval (CI regression)

`make eval-mock` on Python 3.12 (see `evals/results/latest-mock.md`):

| Metric | Value |
| --- | ---: |
| Exact match | 55 / 55 (100%) |
| Faults injected | 12 |
| Faults recovered | 12 |

Mock scores are **not** the portfolio headline: the mock provider is a **deterministic parser** aligned to the same gold file, used to lock schema/retry behavior in CI. **Live v2 numbers** above reflect real model behavior.

### Failure analysis (v2 live misses)

| Case | What happened | Possible mitigations |
| --- | --- | --- |
| **case_014** | Title missing brand prefix: model returned `Series 14 Premium Item`; gold expects `Lumen Desk Co Series 14 Premium Item`. Brand field was still correct. | Prompt: “title must include brand when present in text”; post-check comparing title prefix to `brand`; or accept normalized title rules in gold. |
| **case_054** | Dimensions **length** and **width** swapped vs gold (model 39×11×16 cm; gold 11×39×16 cm). Height and units matched. | Prompt dimension ordering example; canonical sort (min×mid×max) in post-processing for scoring only; human review for physical plausibility. |

### Known limitations

- **Synthetic data only** — fixtures are generated emails/listings, not production supplier traffic.
- **Single model** — MiniMax-M3.1-Flash on one date; no multi-model or temperature sweep reported here.
- **Live eval without fault injection** — resilience to 429/timeout/broken JSON is demonstrated on **mock** only.
- **Portfolio demo** — inspired by a TypeScript extractor project; not a production system with users, SLAs, or monitoring beyond basic counters.

### How to reproduce

```bash
# Offline (CI): lint, typecheck, tests, mock eval with fault injection
make install
make ci

# Mock eval only
make eval-mock

# Live MiniMax (requires MINIMAX_API_KEY; results gitignored except committed snapshot)
export MINIMAX_API_KEY='your-key-here'
export MINIMAX_BASE_URL='https://api.minimax.io/v1'
export MINIMAX_MODEL='MiniMax-M3.1-Flash'
make eval-minimax
```

Fresh live output is written to `evals/results/latest-minimax.json` and `.md` (gitignored). Compare against `evals/results/minimax-live-2026-12-04.json` for the v2 reference run.

## License

MIT — see [LICENSE](LICENSE).