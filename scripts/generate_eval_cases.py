#!/usr/bin/env python3
"""Generate 50+ synthetic eval cases with fictional brands."""

from __future__ import annotations

import json
import random
from pathlib import Path

BRANDS = [
    "Northwall Outfitters",
    "Cedar & Coil",
    "Maribel Home",
    "KitePeak Sports",
    "Lumen Desk Co",
    "Harbor Pet Supply",
    "Stonehart Kitchen",
    "Velvet Circuit",
    "Briarline Garden",
    "Orbit Sound Lab",
]

CATEGORIES = [
    "Outdoor > Backpacks",
    "Home > Furniture",
    "Electronics > Audio",
    "Kitchen > Cookware",
    "Pet > Food",
    "Sports > Running",
    "Office > Desks",
    "Garden > Tools",
]


def case(i: int) -> dict:
    rng = random.Random(i * 17 + 3)
    brand = BRANDS[i % len(BRANDS)]
    category = CATEGORIES[i % len(CATEGORIES)]
    sku = f"SKU-{brand.split()[0].upper()}-{1000 + i}"
    price = round(rng.uniform(9.5, 499.0), 2)
    currency = rng.choice(["USD", "EUR", "GBP", "VND", "CAD"])
    price_txt = (
        f"${price}"
        if currency == "USD"
        else f"€{price}"
        if currency == "EUR"
        else f"{price} {currency}"
    )
    w_val = round(rng.uniform(0.2, 8.0), 2)
    w_unit = rng.choice(["kg", "lb", "g"])
    dims = (
        f"{rng.randint(10, 80)} x {rng.randint(10, 80)} x {rng.randint(5, 40)} cm"
        if rng.random() > 0.3
        else ""
    )
    title = f"{brand} Series {i} Premium Item"
    variants: list[dict] = []
    if i % 5 == 0:
        variants = [
            {"name": "Small", "sku": None, "price": None, "attributes": {}},
            {"name": "Large", "sku": None, "price": None, "attributes": {}},
        ]
    if i % 2 == 0:
        attr_line = "Color: Midnight"
        attributes = {"color": "Midnight"}
    else:
        attr_line = "Material: Recycled nylon"
        attributes = {"material": "Recycled nylon"}
    text_parts = [
        "EMAIL FORWARD — please list this sku asap",
        f"Product: {title}",
        f"Brand: {brand}",
        f"Item #{sku}",
        f"Price: {price_txt} (list)",
        f"Category: {category}",
        attr_line,
    ]
    if dims:
        text_parts.append(f"Dims {dims}")
    text_parts.append(f"Weight approx {w_val} {w_unit}")
    if variants:
        text_parts.append("Variant: Small")
        text_parts.append("Variant: Large")
    text = "\n".join(text_parts)
    gold = {
        "title": title,
        "brand": brand,
        "sku": sku,
        "price": {"amount": price, "currency": currency},
        "variants": variants,
        "attributes": attributes,
        "dimensions": None,
        "weight": {"value": w_val, "unit": w_unit},
        "category": category,
    }
    if dims:
        parts = [float(x) for x in dims.replace(" cm", "").split(" x ")]
        gold["dimensions"] = {
            "length": parts[0],
            "width": parts[1],
            "height": parts[2],
            "unit": "cm",
        }
    return {"id": f"case_{i:03d}", "text": text, "gold": gold}


def main() -> None:
    out = Path(__file__).resolve().parents[1] / "evals" / "cases" / "gold.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = [case(i) for i in range(1, 56)]
    with out.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    print(f"Wrote {len(rows)} cases to {out}")


if __name__ == "__main__":
    main()