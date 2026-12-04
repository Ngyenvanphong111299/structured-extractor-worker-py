from __future__ import annotations

from typing import Any

from structured_extractor.models.product import ProductRecord, Variant, WeightUnit
from structured_extractor.normalization.units import normalize_dimensions, normalize_weight


def load_gold(raw: dict[str, Any]) -> ProductRecord:
    return ProductRecord.model_validate(raw)


def _normalize_attributes(attrs: dict[str, str]) -> dict[str, str]:
    return {k.strip().lower(): v.strip() for k, v in attrs.items()}


def _normalize_variants(variants: list[Variant]) -> list[dict[str, Any]]:
    """Compare sellable options by name/sku/price; variant.attributes are not scored."""
    out: list[dict[str, Any]] = []
    for v in variants:
        price = None
        if v.price is not None:
            price = {
                "amount": round(v.price.amount, 2),
                "currency": v.price.currency.value,
            }
        out.append({"name": v.name, "sku": v.sku, "price": price, "attributes": {}})
    return out


def product_to_comparable(p: ProductRecord) -> dict[str, Any]:
    d = p.model_dump(mode="json")
    if p.price:
        d["price"] = {
            "amount": round(p.price.amount, 2),
            "currency": p.price.currency.value,
        }
    if p.dimensions:
        nd = normalize_dimensions(p.dimensions)
        d["dimensions"] = {
            "length": round(nd.length, 2),
            "width": round(nd.width, 2),
            "height": round(nd.height, 2),
            "unit": nd.unit.value,
        }
    if p.weight:
        nw = normalize_weight(p.weight, target_unit=WeightUnit.KG)
        d["weight"] = {"value": round(nw.value, 3), "unit": WeightUnit.KG.value}
    d["attributes"] = _normalize_attributes(p.attributes)
    d["variants"] = _normalize_variants(p.variants)
    return d


def exact_match(pred: ProductRecord, gold: ProductRecord) -> bool:
    return product_to_comparable(pred) == product_to_comparable(gold)


def field_scores(pred: ProductRecord, gold: ProductRecord) -> dict[str, float]:
    pg = product_to_comparable(pred)
    gg = product_to_comparable(gold)
    fields = [
        "title",
        "brand",
        "sku",
        "price",
        "variants",
        "attributes",
        "dimensions",
        "weight",
        "category",
    ]
    scores: dict[str, float] = {}
    for f in fields:
        scores[f] = 1.0 if pg.get(f) == gg.get(f) else 0.0
    return scores


def field_diff_lines(pred: dict[str, Any], gold: dict[str, Any]) -> list[str]:
    keys = [
        "title",
        "brand",
        "sku",
        "price",
        "variants",
        "attributes",
        "dimensions",
        "weight",
        "category",
    ]
    lines: list[str] = []
    for key in keys:
        if pred.get(key) != gold.get(key):
            lines.append(f"{key}: pred={pred.get(key)!r} gold={gold.get(key)!r}")
    return lines


def aggregate_field_scores(all_scores: list[dict[str, float]]) -> dict[str, float]:
    if not all_scores:
        return {}
    keys = all_scores[0].keys()
    return {k: sum(row[k] for row in all_scores) / len(all_scores) for k in keys}


def summarize_markdown(
    *,
    provider: str,
    n_cases: int,
    exact: int,
    field_avg: dict[str, float],
    faults_injected: int,
    faults_recovered: int,
    latency_p50_ms: float | None = None,
    latency_p95_ms: float | None = None,
    prompt_tokens_sum: int | None = None,
    completion_tokens_sum: int | None = None,
    total_tokens_sum: int | None = None,
    model: str | None = None,
    base_url: str | None = None,
    failures: list[dict[str, Any]] | None = None,
) -> str:
    lines = [
        f"# Eval results ({provider})",
        "",
    ]
    if model:
        lines.append(f"Model: **{model}** · base: `{base_url}`")
        lines.append("")
    lines.extend(
        [
            f"- Cases: **{n_cases}**",
            f"- Exact match: **{exact}** ({exact / n_cases:.1%})",
            f"- Faults injected: **{faults_injected}**",
            f"- Faults recovered: **{faults_recovered}**",
        ]
    )
    if latency_p50_ms is not None:
        lines.append(f"- Latency p50 (ms): **{latency_p50_ms:.0f}**")
        lines.append(f"- Latency p95 (ms): **{latency_p95_ms:.0f}**")
    if prompt_tokens_sum is not None:
        lines.append(f"- Prompt tokens (sum): **{prompt_tokens_sum}**")
        lines.append(f"- Completion tokens (sum): **{completion_tokens_sum}**")
        lines.append(f"- Total tokens (sum): **{total_tokens_sum}**")
    lines.extend(
        [
            "",
            "## Field-level accuracy",
            "",
            "| Field | Accuracy |",
            "| --- | ---: |",
        ]
    )
    for k, v in sorted(field_avg.items()):
        lines.append(f"| {k} | {v:.1%} |")
    if failures is not None:
        lines.extend(["", "## Failures", ""])
        if not failures:
            lines.append("None.")
        else:
            for row in failures:
                diff_txt = "; ".join(row.get("diffs") or []) or row.get("error") or "unknown"
                if len(diff_txt) > 500:
                    diff_txt = diff_txt[:500] + "…"
                lines.append(f"- **{row.get('id')}**: {diff_txt}")
    lines.append("")
    return "\n".join(lines)
