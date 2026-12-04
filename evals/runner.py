from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evals.scoring import (  # noqa: E402
    aggregate_field_scores,
    exact_match,
    field_scores,
    load_gold,
    summarize_markdown,
)
from structured_extractor.config import Settings  # noqa: E402
from structured_extractor.extraction.service import ExtractionService  # noqa: E402
from structured_extractor.llm.mock import MockLLMClient  # noqa: E402
from structured_extractor.logging_setup import configure_logging  # noqa: E402

CASES_PATH = ROOT / "evals" / "cases" / "gold.jsonl"
RESULTS_DIR = ROOT / "evals" / "results"


async def run_eval(provider: str, fault_injection: bool) -> int:
    configure_logging(os.environ.get("LOG_LEVEL", "WARNING"))
    settings = Settings(llm_provider=provider)
    faults_injected = 0
    faults_recovered = 0

    cases = []
    with CASES_PATH.open(encoding="utf-8") as f:
        for line in f:
            cases.append(json.loads(line))

    rows_out = []
    field_score_list: list[dict[str, float]] = []
    exact_count = 0
    start = time.perf_counter()

    for idx, case in enumerate(cases):
        fault_mode = None
        if fault_injection and provider == "mock" and idx < 9:
            fault_mode = ["broken_json", "missing_fields", "429"][idx % 3]
            faults_injected += 1
            llm = MockLLMClient(fault_mode=fault_mode, fault_after_attempt=1)
        else:
            llm = MockLLMClient() if provider == "mock" else None

        if provider == "minimax":
            from structured_extractor.llm.factory import create_llm_client

            llm = create_llm_client(settings)

        assert llm is not None
        service = ExtractionService(settings, llm)
        gold = load_gold(case["gold"])
        try:
            resp = await service.extract(case["text"], request_id=case["id"])
            pred = resp.product
            if fault_mode:
                faults_recovered += 1
        except Exception as exc:
            rows_out.append({"id": case["id"], "error": str(exc), "fault_mode": fault_mode})
            continue

        em = exact_match(pred, gold)
        fs = field_scores(pred, gold)
        field_score_list.append(fs)
        if em:
            exact_count += 1
        rows_out.append(
            {
                "id": case["id"],
                "exact_match": em,
                "field_scores": fs,
                "predicted": pred.model_dump(mode="json"),
                "gold": gold.model_dump(mode="json"),
                "attempts": resp.attempts,
                "fault_mode": fault_mode,
            }
        )

    elapsed = time.perf_counter() - start
    field_avg = aggregate_field_scores(field_score_list)
    summary = {
        "provider": provider,
        "timestamp": datetime.now(UTC).isoformat(),
        "n_cases": len(cases),
        "exact_match_count": exact_count,
        "exact_match_rate": exact_count / len(cases),
        "field_accuracy": field_avg,
        "faults_injected": faults_injected,
        "faults_recovered": faults_recovered,
        "elapsed_seconds": round(elapsed, 2),
        "cases": rows_out,
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    json_path = RESULTS_DIR / f"{provider}-{stamp}.json"
    md_path = RESULTS_DIR / f"{provider}-{stamp}.md"
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    md_path.write_text(
        summarize_markdown(
            provider=provider,
            n_cases=len(cases),
            exact=exact_count,
            field_avg=field_avg,
            faults_injected=faults_injected,
            faults_recovered=faults_recovered,
        ),
        encoding="utf-8",
    )
    # stable pointers for README / CI
    latest_json = RESULTS_DIR / f"latest-{provider}.json"
    latest_md = RESULTS_DIR / f"latest-{provider}.md"
    latest_json.write_text(json_path.read_text(encoding="utf-8"), encoding="utf-8")
    latest_md.write_text(md_path.read_text(encoding="utf-8"), encoding="utf-8")

    print(json.dumps({k: summary[k] for k in summary if k != "cases"}, indent=2))
    return 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["mock", "minimax"], default="mock")
    parser.add_argument("--fault-injection", action="store_true")
    args = parser.parse_args()
    fault = args.fault_injection or args.provider == "mock"
    raise SystemExit(asyncio.run(run_eval(args.provider, fault)))


if __name__ == "__main__":
    main()
