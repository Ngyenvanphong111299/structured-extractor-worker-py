from structured_extractor.models.product import CurrencyCode

SYMBOL_MAP: dict[str, CurrencyCode] = {
    "$": CurrencyCode.USD,
    "US$": CurrencyCode.USD,
    "USD": CurrencyCode.USD,
    "€": CurrencyCode.EUR,
    "EUR": CurrencyCode.EUR,
    "£": CurrencyCode.GBP,
    "GBP": CurrencyCode.GBP,
    "¥": CurrencyCode.JPY,
    "JPY": CurrencyCode.JPY,
    "₫": CurrencyCode.VND,
    "VND": CurrencyCode.VND,
    "CAD": CurrencyCode.CAD,
    "C$": CurrencyCode.CAD,
    "AUD": CurrencyCode.AUD,
    "A$": CurrencyCode.AUD,
    "CNY": CurrencyCode.CNY,
    "RMB": CurrencyCode.CNY,
}


def normalize_currency_code(raw: str) -> CurrencyCode:
    stripped = raw.strip()
    if stripped in SYMBOL_MAP:
        return SYMBOL_MAP[stripped]
    key = stripped.upper()
    if key in SYMBOL_MAP:
        return SYMBOL_MAP[key]
    if key in {c.value for c in CurrencyCode}:
        return CurrencyCode(key)
    raise ValueError(f"Unsupported currency: {raw!r}")
