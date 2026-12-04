import json
import re
from typing import Any

from pydantic import ValidationError

from structured_extractor.models.product import ProductRecord


def strip_json_fence(content: str) -> str:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def parse_product_json(content: str) -> ProductRecord:
    raw = strip_json_fence(content)
    data: Any = json.loads(raw)
    return ProductRecord.model_validate(data)


def format_validation_errors(exc: ValidationError) -> str:
    lines = []
    for err in exc.errors():
        loc = ".".join(str(x) for x in err.get("loc", ()))
        lines.append(f"{loc}: {err.get('msg')}")
    return "\n".join(lines)
