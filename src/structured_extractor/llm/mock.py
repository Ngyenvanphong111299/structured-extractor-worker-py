import asyncio
import hashlib
import json
import re
from typing import Any

from structured_extractor.llm.base import LLMClient, LLMCompletionResult
from structured_extractor.models.product import CurrencyCode


class MockLLMClient(LLMClient):
    """Deterministic mock: parses heuristics from text into product JSON."""

    def __init__(
        self,
        *,
        fault_mode: str | None = None,
        fault_after_attempt: int = 0,
    ) -> None:
        self.fault_mode = fault_mode
        self.fault_after_attempt = fault_after_attempt
        self._attempt = 0

    async def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        timeout: float,
    ) -> LLMCompletionResult:
        _ = system_prompt
        self._attempt += 1
        await asyncio.sleep(min(0.01, timeout * 0.001))

        if self.fault_mode == "timeout" and self._attempt <= self.fault_after_attempt:
            await asyncio.sleep(timeout + 1.0)

        if self.fault_mode == "broken_json" and self._attempt <= self.fault_after_attempt:
            return LLMCompletionResult(
                content="{title: broken",
                prompt_tokens=10,
                completion_tokens=5,
            )

        if self.fault_mode == "missing_fields" and self._attempt <= self.fault_after_attempt:
            return LLMCompletionResult(
                content=json.dumps({"brand": "OnlyBrand"}),
                prompt_tokens=10,
                completion_tokens=8,
            )

        if self.fault_mode == "429" and self._attempt <= self.fault_after_attempt:
            raise MockRateLimitError("rate limited")

        text = _extract_source_block(user_prompt)
        product = _heuristic_extract(text)
        return LLMCompletionResult(
            content=json.dumps(product),
            prompt_tokens=max(50, len(user_prompt) // 4),
            completion_tokens=max(30, len(json.dumps(product)) // 4),
            total_tokens=None,
        )


class MockRateLimitError(Exception):
    pass


def _extract_source_block(user_prompt: str) -> str:
    m = re.search(r"---\n(.*)\n---", user_prompt, re.DOTALL)
    return m.group(1).strip() if m else user_prompt


def _heuristic_extract(text: str) -> dict[str, Any]:
    title = _first_line_title(text)
    brand = _find_brand(text)
    sku = _find_sku(text)
    price = _find_price(text)
    category = _find_category(text)
    dims = _find_dimensions(text)
    weight = _find_weight(text)
    variants = _find_variants(text)
    attributes = _find_attributes(text)
    return {
        "title": title,
        "brand": brand,
        "sku": sku,
        "price": price,
        "variants": variants,
        "attributes": attributes,
        "dimensions": dims,
        "weight": weight,
        "category": category,
    }


def _first_line_title(text: str) -> str:
    m = re.search(r"product\s*:\s*(.+)", text, re.I)
    if m:
        return m.group(1).strip()[:200]
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if re.search(r"email|forward|please list", line, re.I):
            continue
        line = re.sub(r"^(?:product|item)\s*:\s*", "", line, flags=re.I)
        return line[:200]
    digest = hashlib.sha256(text.encode()).hexdigest()[:8]
    return f"Unknown Product {digest}"


def _find_brand(text: str) -> str | None:
    m = re.search(r"(?:brand|maker|by)\s*[:\-]\s*([^\n]+)", text, re.I)
    return m.group(1).strip() if m else None


def _find_sku(text: str) -> str | None:
    m = re.search(r"item\s*#\s*([A-Z0-9][A-Z0-9\-_/]{2,24})", text, re.I)
    if m:
        return m.group(1).strip()
    m = re.search(r"(?:sku|model)\s*[:\-]\s*([A-Z0-9][A-Z0-9\-_/]{2,24})", text, re.I)
    return m.group(1).strip() if m else None


def _find_price(text: str) -> dict[str, Any] | None:
    m = re.search(r"([€£$₫])\s*([\d,]+\.?\d*)", text)
    if m:
        sym, amt = m.group(1), m.group(2)
        return {
            "amount": float(amt.replace(",", "")),
            "currency": _symbol_currency(sym).value,
        }
    m = re.search(
        r"([\d,]+\.?\d*)\s*(USD|EUR|GBP|JPY|VND|CAD|AUD|CNY)\b",
        text,
        re.I,
    )
    if m:
        return {
            "amount": float(m.group(1).replace(",", "")),
            "currency": m.group(2).upper(),
        }
    m = re.search(r"price\s*[:\-]?\s*\$?\s*([\d,]+\.?\d*)", text, re.I)
    if m:
        return {"amount": float(m.group(1).replace(",", "")), "currency": CurrencyCode.USD.value}
    return None


def _symbol_currency(sym: str) -> CurrencyCode:
    return {
        "$": CurrencyCode.USD,
        "€": CurrencyCode.EUR,
        "£": CurrencyCode.GBP,
        "₫": CurrencyCode.VND,
    }.get(sym, CurrencyCode.USD)


def _find_category(text: str) -> str | None:
    m = re.search(r"category\s*[:\-]\s*([^\n]+)", text, re.I)
    return m.group(1).strip() if m else None


def _find_dimensions(text: str) -> dict[str, Any] | None:
    m = re.search(
        r"(\d+\.?\d*)\s*[x×]\s*(\d+\.?\d*)\s*[x×]\s*(\d+\.?\d*)\s*(cm|mm|in|inches|\"|m)\b",
        text,
        re.I,
    )
    if not m:
        return None
    unit = m.group(4).lower().replace("inches", "in").replace('"', "in")
    return {
        "length": float(m.group(1)),
        "width": float(m.group(2)),
        "height": float(m.group(3)),
        "unit": unit,
    }


def _find_weight(text: str) -> dict[str, Any] | None:
    m = re.search(r"(\d+\.?\d*)\s*(kg|g|lb|lbs|oz)\b", text, re.I)
    if not m:
        return None
    unit = m.group(2).lower().replace("lbs", "lb")
    return {"value": float(m.group(1)), "unit": unit}


def _find_variants(text: str) -> list[dict[str, Any]]:
    variants: list[dict[str, Any]] = []
    for m in re.finditer(r"variant\s*[:\-]\s*([^\n;]+)", text, re.I):
        name = m.group(1).strip()
        variants.append({"name": name, "sku": None, "price": None, "attributes": {}})
    return variants


def _find_attributes(text: str) -> dict[str, str]:
    skip = {
        "brand",
        "sku",
        "price",
        "category",
        "variant",
        "product",
        "item",
        "color",
        "material",
    }
    attrs: dict[str, str] = {}
    for line in text.splitlines():
        m = re.match(r"^\s*([A-Za-z][\w\s]{0,24})\s*:\s*([^\n;]+)\s*$", line)
        if not m:
            continue
        key = m.group(1).strip().lower()
        if key in skip:
            continue
        val = m.group(2).strip()
        if len(val) < 80:
            attrs[key] = val
    return attrs
