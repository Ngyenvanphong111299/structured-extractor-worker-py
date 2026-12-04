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
| `MINIMAX_BASE_URL` | OpenAI-compatible base URL |
| `MINIMAX_MODEL` | Model name |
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
export MINIMAX_BASE_URL='https://api.minimax.chat/v1'   # if needed
export MINIMAX_MODEL='abab6.5s-chat'                      # if needed
make eval-minimax
```

Results are written to `evals/results/latest-minimax.json` and `.md`.

## Eval results (mock)

From `make eval-mock` on Python 3.12 (committed snapshot: `evals/results/latest-mock.md`):

| Metric | Value |
| --- | ---: |
| Cases | 55 |
| Exact match | 55 (100.0%) |
| Faults injected | 9 |
| Faults recovered | 9 |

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

> **Placeholder:** Run `make eval-minimax` with `MINIMAX_API_KEY` set and paste the summary table from `evals/results/latest-minimax.md` here after a live run.

## License

MIT — see [LICENSE](LICENSE).