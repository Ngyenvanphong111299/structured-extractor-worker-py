from structured_extractor.models.product import Dimensions, LengthUnit, Weight, WeightUnit
from structured_extractor.normalization.currency import normalize_currency_code
from structured_extractor.normalization.units import normalize_dimensions, normalize_weight


def test_currency() -> None:
    assert normalize_currency_code("usd") == normalize_currency_code("USD")
    assert normalize_currency_code("€") == normalize_currency_code("EUR")


def test_dimensions_to_cm() -> None:
    d = Dimensions(length=10, width=5, height=2, unit=LengthUnit.IN)
    nd = normalize_dimensions(d, LengthUnit.CM)
    assert nd.unit == LengthUnit.CM
    assert abs(nd.length - 25.4) < 0.01


def test_weight_to_kg() -> None:
    w = Weight(value=1000, unit=WeightUnit.G)
    nk = normalize_weight(w, WeightUnit.KG)
    assert nk.unit == WeightUnit.KG
    assert abs(nk.value - 1.0) < 0.0001
