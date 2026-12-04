import pytest

from structured_extractor.config import Settings
from structured_extractor.extraction.service import ExtractionService
from structured_extractor.llm.mock import MockLLMClient


@pytest.mark.asyncio
async def test_repair_after_missing_fields() -> None:
    settings = Settings(llm_provider="mock", llm_max_retries=3)
    llm = MockLLMClient(fault_mode="missing_fields", fault_after_attempt=1)
    service = ExtractionService(settings, llm)
    text = "Product: Cedar Lamp\nBrand: Cedar & Coil\nPrice: $24.00\nSKU: SKU-X-1"
    result = await service.extract(text)
    assert result.attempts >= 2
    assert result.product.title
