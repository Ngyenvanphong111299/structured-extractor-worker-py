from __future__ import annotations

from typing import Any

from structured_extractor.models.product import ProductRecord, WeightUnit
from structured_extractor.normalization.units import normalize_dimensions, normalize_weight


def load_gold(raw: dict[str, Any]) -> ProductRecord:
    return ProductRecord.model_validate(raw)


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
) -> str:
    lines = [
        f"# Eval results ({provider})",
        "",
        f"- Cases: **{n_cases}**",
        f"- Exact match: **{exact}** ({exact / n_cases:.1%})",
        f"- Faults injected: **{faults_injected}**",
        f"- Faults recovered: **{faults_recovered}**",
        "",
        "## Field-level accuracy",
        "",
        "| Field | Accuracy |",
        "| --- | ---: |",
    ]
    for k, v in sorted(field_avg.items()):
        lines.append(f"| {k} | {v:.1%} |")
    lines.append("")
    return "\n".join(lines)
