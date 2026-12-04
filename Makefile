.PHONY: install lint typecheck test eval-mock eval-minimax run docker-build

PYTHON ?= python3.12
UV ?= uv

install:
	@if command -v $(UV) >/dev/null 2>&1; then \
		$(UV) sync --all-extras; \
	else \
		$(PYTHON) -m pip install -e ".[dev]"; \
	fi

lint:
	ruff check src tests evals
	ruff format --check src tests evals

typecheck:
	mypy src/structured_extractor

test:
	pytest -q

eval-mock:
	LLM_PROVIDER=mock PYTHONPATH=src:. $(PYTHON) -m evals.runner --provider mock --fault-injection

eval-minimax:
	@test -n "$$MINIMAX_API_KEY" || (echo "MINIMAX_API_KEY is required" && exit 1)
	LLM_PROVIDER=minimax PYTHONPATH=src:. $(PYTHON) -m evals.runner --provider minimax

run:
	uvicorn structured_extractor.main:app --host 0.0.0.0 --port 8000 --reload

docker-build:
	docker build -t structured-extractor-worker:latest .

ci: lint typecheck test eval-mock