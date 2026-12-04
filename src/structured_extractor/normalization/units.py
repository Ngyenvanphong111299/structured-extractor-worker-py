from structured_extractor.models.product import Dimensions, LengthUnit, Weight, WeightUnit

_INCH_TO_CM = 2.54
_LB_TO_KG = 0.45359237
_OZ_TO_G = 28.349523125


def normalize_dimensions(d: Dimensions, target_unit: LengthUnit = LengthUnit.CM) -> Dimensions:
    """Convert dimensions to a canonical unit for comparison (default cm)."""
    factor = _length_to_cm(d.unit)
    l_cm = d.length * factor
    w_cm = d.width * factor
    h_cm = d.height * factor
    out_factor = _length_to_cm(target_unit)
    return Dimensions(
        length=round(l_cm / out_factor, 4),
        width=round(w_cm / out_factor, 4),
        height=round(h_cm / out_factor, 4),
        unit=target_unit,
    )


def normalize_weight(w: Weight, target_unit: WeightUnit = WeightUnit.KG) -> Weight:
    grams = _weight_to_grams(w)
    if target_unit == WeightUnit.KG:
        return Weight(value=round(grams / 1000, 4), unit=WeightUnit.KG)
    if target_unit == WeightUnit.G:
        return Weight(value=round(grams, 4), unit=WeightUnit.G)
    if target_unit == WeightUnit.LB:
        return Weight(value=round(grams / (_LB_TO_KG * 1000), 4), unit=WeightUnit.LB)
    if target_unit == WeightUnit.OZ:
        return Weight(value=round(grams / _OZ_TO_G, 4), unit=WeightUnit.OZ)
    raise ValueError(f"unsupported target unit {target_unit}")


def _length_to_cm(unit: LengthUnit) -> float:
    if unit == LengthUnit.CM:
        return 1.0
    if unit == LengthUnit.MM:
        return 0.1
    if unit == LengthUnit.M:
        return 100.0
    if unit == LengthUnit.IN:
        return _INCH_TO_CM
    raise ValueError(unit)


def _weight_to_grams(w: Weight) -> float:
    if w.unit == WeightUnit.G:
        return w.value
    if w.unit == WeightUnit.KG:
        return w.value * 1000
    if w.unit == WeightUnit.LB:
        return w.value * _LB_TO_KG * 1000
    if w.unit == WeightUnit.OZ:
        return w.value * _OZ_TO_G
    raise ValueError(w.unit)
