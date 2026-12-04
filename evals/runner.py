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
    field_diff_lines,
    field_scores,
    load_gold,
    product_to_comparable,
    summarize_markdown,
)
from evals.stats import TokenTrackingClient, percentile  # noqa: E402
from structured_extractor.config import Settings  # noqa: E402
from structured_extractor.extraction.service import ExtractionService  # noqa: E402
from structured_extractor.llm.factory import create_llm_client  # noqa: E402
from structured_extractor.llm.mock import MockLLMClient  # noqa: E402
from structured_extractor.logging_setup import configure_logging  # noqa: E402

CASES_PATH = ROOT / "evals" / "cases" / "gold.jsonl"
RESULTS_DIR = ROOT / "evals" / "results"
FAULT_MODES = ("broken_json", "missing_fields", "429", "timeout")


async def run_eval(provider: str, fault_injection: bool) -> int:
    configure_logging(os.environ.get("LOG_LEVEL", "WARNING"))
    settings = Settings(
        llm_provider=provider,
        extract_timeout_seconds=1.0 if provider == "mock" else 60.0,
    )

    if provider == "minimax" and not settings.minimax_api_key:
        print("MINIMAX_API_KEY is not set", file=sys.stderr)
        return 2

    cases = []
    with CASES_PATH.open(encoding="utf-8") as f:
        for line in f:
            cases.append(json.loads(line))

    tracker: TokenTrackingClient | None = None
    shared_service: ExtractionService | None = None
    if provider == "minimax":
        inner = create_llm_client(settings)
        tracker = TokenTrackingClient(inner)
        shared_service = ExtractionService(settings, tracker)

    rows_out: list[dict] = []
    field_score_list: list[dict[str, float]] = []
    latencies: list[float] = []
    exact_count = 0
    faults_injected = 0
    faults_recovered = 0
    start = time.perf_counter()

    for idx, case in enumerate(cases):
        fault_mode: str | None = None
        if fault_injection and provider == "mock" and idx < len(FAULT_MODES) * 3:
            fault_mode = FAULT_MODES[idx % len(FAULT_MODES)]
            faults_injected += 1
            llm = MockLLMClient(fault_mode=fault_mode, fault_after_attempt=1)
            service = ExtractionService(settings, llm)
        elif provider == "minimax":
            assert shared_service is not None
            service = shared_service
        else:
            service = ExtractionService(settings, MockLLMClient())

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
        latencies.append(resp.latency_ms)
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
                "latency_ms": resp.latency_ms,
                "fault_mode": fault_mode,
            }
        )

    elapsed = time.perf_counter() - start
    field_avg = aggregate_field_scores(field_score_list)
    overall_field = sum(field_avg.values()) / len(field_avg) if field_avg else 0.0
    p50 = percentile(latencies, 50)
    p95 = percentile(latencies, 95)

    failure_rows: list[dict] = []
    for row in rows_out:
        if row.get("error"):
            failure_rows.append(
                {"id": row["id"], "error": row.get("error"), "diffs": [f"error: {row['error']}"]}
            )
            continue
        if not row.get("exact_match"):
            pred_rec = load_gold(row["predicted"])
            gold_rec = load_gold(row["gold"])
            failure_rows.append(
                {
                    "id": row["id"],
                    "diffs": field_diff_lines(
                        product_to_comparable(pred_rec),
                        product_to_comparable(gold_rec),
                    ),
                }
            )

    summary: dict = {
        "provider": provider,
        "timestamp": datetime.now(UTC).isoformat(),
        "n_cases": len(cases),
        "scored_cases": len(field_score_list),
        "exact_match_count": exact_count,
        "exact_match_rate": exact_count / len(cases) if cases else 0.0,
        "field_accuracy": field_avg,
        "field_accuracy_overall": overall_field,
        "faults_injected": faults_injected,
        "faults_recovered": faults_recovered,
        "latency_p50_ms": p50,
        "latency_p95_ms": p95,
        "latency_mean_ms": (sum(latencies) / len(latencies)) if latencies else None,
        "elapsed_seconds": round(elapsed, 2),
        "failures": failure_rows,
        "cases": rows_out,
    }

    if provider == "minimax" and tracker is not None:
        summary.update(
            {
                "model": settings.minimax_model,
                "base_url": settings.minimax_base_url,
                "prompt_tokens_sum": tracker.prompt_tokens,
                "completion_tokens_sum": tracker.completion_tokens,
                "total_tokens_sum": tracker.total_tokens,
                "llm_calls": tracker.calls,
            }
        )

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
            latency_p50_ms=p50,
            latency_p95_ms=p95,
            prompt_tokens_sum=summary.get("prompt_tokens_sum"),
            completion_tokens_sum=summary.get("completion_tokens_sum"),
            total_tokens_sum=summary.get("total_tokens_sum"),
            model=summary.get("model"),
            base_url=summary.get("base_url"),
            failures=failure_rows,
        ),
        encoding="utf-8",
    )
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
