import pytest
from pydantic import ValidationError

from structured_extractor.extraction.parser import parse_product_json, strip_json_fence
from structured_extractor.models.product import CurrencyCode


def test_strip_fence() -> None:
    assert strip_json_fence('```json\n{"title":"x"}\n```') == '{"title":"x"}'


def test_parse_valid() -> None:
    raw = '{"title": "Desk Lamp", "price": {"amount": 19.99, "currency": "usd"}}'
    product = parse_product_json(raw)
    assert product.title == "Desk Lamp"
    assert product.price is not None
    assert product.price.currency == CurrencyCode.USD


def test_parse_invalid() -> None:
    with pytest.raises(ValidationError):
        parse_product_json("{}")
