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

### Eval gold conventions

- Every fixture includes either `Color: ...` or `Material: ...`; gold stores them under product `attributes` with lowercase keys.
- Color is an **attribute**, not a variant. `variants` appear only when the text lists `Variant: Small` / `Large` (name encodes size; no `size` attribute on variants).
- Scoring compares variant `name` / `sku` / `price` only (variant `attributes` are ignored for fairness).

## Eval results (mock)

From `make eval-mock` on Python 3.12 (committed snapshot: `evals/results/latest-mock.md`):

| Metric | Value |
| --- | ---: |
| Cases | 55 |
| Exact match | 55 (100.0%) |
| Faults injected | 12 |
| Faults recovered | 12 |

| Field | Accuracy |
| --- | ---: |
| title | 100.0% |
| brand | 100.0% |
| sku | 100.0% |
| price | 100.0% |
| variants | 100.0% |
| attributes | 100.0% |
| dimensions | 100.0% |
| weight | 100.0% |
| category | 100.0% |

## Eval results (MiniMax live)

Official runner (`make eval-minimax`), **MiniMax-M3.1-Flash** at `https://api.minimax.io/v1`, **2026-12-04**, 55 cases. Live runs do **not** inject faults. Committed snapshot: `evals/results/minimax-live-2026-12-04.json`.

| Metric | Value |
| --- | ---: |
| Exact match | 53 / 55 (96.36%) |
| Macro field accuracy | 99.60% |
| API errors | 0 (all cases succeeded on first attempt) |
| Latency p50 / p95 (ms) | 2455 / 5964 |
| Tokens (prompt + completion = total) | 33,910 + 12,978 = 46,888 |

| Field | Accuracy |
| --- | ---: |
| brand, sku, price, variants, attributes, weight, category | 100% |
| title | 54 / 55 |
| dimensions | 54 / 55 |

**Honest misses (2):**

- **case_014** — Dropped the brand prefix from the title (`Series 14 Premium Item` vs gold `Lumen Desk Co Series 14 Premium Item`).
- **case_054** — Swapped length and width in dimensions (39×11×16 cm vs gold 11×39×16 cm).

## License

MIT — see [LICENSE](LICENSE).