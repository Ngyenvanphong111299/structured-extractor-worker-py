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


def extract_json_object_text(content: str) -> str:
    """Return the first balanced `{...}` JSON object substring from prose."""
    text = strip_json_fence(content)
    start = text.find("{")
    if start < 0:
        return text
    depth = 0
    in_string = False
    escape = False
    for pos in range(start, len(text)):
        ch = text[pos]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : pos + 1]
    return text[start:]


def parse_product_json(content: str) -> ProductRecord:
    raw = extract_json_object_text(content)
    data: Any = json.loads(raw)
    return ProductRecord.model_validate(data)


def format_validation_errors(exc: ValidationError) -> str:
    lines = []
    for err in exc.errors():
        loc = ".".join(str(x) for x in err.get("loc", ()))
        lines.append(f"{loc}: {err.get('msg')}")
    return "\n".join(lines)
