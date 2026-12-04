from structured_extractor.models.product import ProductRecord

SYSTEM_PROMPT_V1 = """You extract structured e-commerce product data from messy supplier text.
Respond with a single JSON object only, no markdown fences.
Use this JSON schema (field names and types):
{
  "title": string (required),
  "brand": string|null,
  "sku": string|null,
  "price": {"amount": number, "currency": "USD"|"EUR"|"GBP"|"JPY"|"VND"|"CAD"|"AUD"|"CNY"}|null,
  "variants": [{"name": string, "sku": string|null, "price": object|null, "attributes": object}],
  "attributes": {string: string},
  "dimensions": {"length": number, "width": number, "height": number,
    "unit": "cm"|"in"|"mm"|"m"}|null,
  "weight": {"value": number, "unit": "g"|"kg"|"lb"|"oz"}|null,
  "category": string|null
}
Rules:
- Put standalone lines such as "Color: ..." or "Material: ..." in product "attributes"
  with lowercase keys ("color", "material"). Do not create a variant row for color alone.
- Use "variants" only when the text lists explicit sellable options (e.g. "Variant: Small").
  The variant "name" is the option label (Small/Large); do not add a separate size field
  on variant.attributes when the name already encodes size.
- Infer missing optional fields as null or empty collections.
- Normalize currency to ISO 4217 codes."""


def build_user_prompt(source_text: str) -> str:
    return f"Extract product information from the following text:\n\n---\n{source_text}\n---"


def build_repair_prompt(source_text: str, invalid_json: str, validation_errors: str) -> str:
    return (
        f"The previous JSON did not validate.\n"
        f"Validation errors:\n{validation_errors}\n\n"
        f"Invalid JSON was:\n{invalid_json}\n\n"
        f"Fix the JSON to match the schema. Source text:\n---\n{source_text}\n---"
    )


def product_json_schema_hint() -> str:
    return ProductRecord.model_json_schema().__str__()
