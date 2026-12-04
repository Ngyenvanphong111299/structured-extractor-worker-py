from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, field_validator


class CurrencyCode(StrEnum):
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"
    JPY = "JPY"
    VND = "VND"
    CAD = "CAD"
    AUD = "AUD"
    CNY = "CNY"


class LengthUnit(StrEnum):
    CM = "cm"
    IN = "in"
    MM = "mm"
    M = "m"


class WeightUnit(StrEnum):
    G = "g"
    KG = "kg"
    LB = "lb"
    OZ = "oz"


class Money(BaseModel):
    amount: float = Field(ge=0)
    currency: CurrencyCode

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, v: Any) -> Any:
        if isinstance(v, str):
            return v.upper().strip()
        return v


class Variant(BaseModel):
    name: str
    sku: str | None = None
    price: Money | None = None
    attributes: dict[str, str] = Field(default_factory=dict)


class Dimensions(BaseModel):
    length: float = Field(gt=0)
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    unit: LengthUnit

    @field_validator("unit", mode="before")
    @classmethod
    def normalize_length_unit(cls, v: Any) -> Any:
        if isinstance(v, str):
            u = v.lower().strip()
            aliases = {
                "inch": "in",
                "inches": "in",
                '"': "in",
                "centimeter": "cm",
                "centimeters": "cm",
                "millimeter": "mm",
                "meter": "m",
            }
            return aliases.get(u, u)
        return v


class Weight(BaseModel):
    value: float = Field(gt=0)
    unit: WeightUnit

    @field_validator("unit", mode="before")
    @classmethod
    def normalize_weight_unit(cls, v: Any) -> Any:
        if isinstance(v, str):
            u = v.lower().strip()
            aliases = {
                "pound": "lb",
                "pounds": "lb",
                "lbs": "lb",
                "ounce": "oz",
                "ounces": "oz",
                "gram": "g",
                "grams": "g",
                "kilogram": "kg",
                "kilograms": "kg",
            }
            return aliases.get(u, u)
        return v


class ProductRecord(BaseModel):
    title: str = Field(min_length=1)
    brand: str | None = None
    sku: str | None = None
    price: Money | None = None
    variants: list[Variant] = Field(default_factory=list)
    attributes: dict[str, str] = Field(default_factory=dict)
    dimensions: Dimensions | None = None
    weight: Weight | None = None
    category: str | None = None


class ExtractRequest(BaseModel):
    text: str = Field(min_length=1)
    request_id: str | None = None


class ExtractResponse(BaseModel):
    request_id: str
    product: ProductRecord
    provider: str
    prompt_version: str
    attempts: int
    latency_ms: float


class JobStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class JobRecord(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    status: JobStatus = JobStatus.PENDING
    request_id: str
    text: str
    result: ExtractResponse | None = None
    error: str | None = None
