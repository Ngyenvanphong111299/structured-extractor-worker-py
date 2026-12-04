import pytest

from structured_extractor.config import Settings
from structured_extractor.extraction.service import ExtractionService
from structured_extractor.llm.mock import MockLLMClient, MockRateLimitError


@pytest.mark.asyncio
async def test_recovers_from_broken_json() -> None:
    settings = Settings(llm_provider="mock", llm_max_retries=3)
    llm = MockLLMClient(fault_mode="broken_json", fault_after_attempt=1)
    service = ExtractionService(settings, llm)
    text = "Product: Lamp\nBrand: Cedar & Coil\nColor: Midnight\nPrice: $12"
    result = await service.extract(text)
    assert result.attempts >= 2
    assert result.product.attributes.get("color") == "Midnight"


@pytest.mark.asyncio
async def test_recovers_from_429() -> None:
    settings = Settings(llm_provider="mock", llm_max_retries=3)
    llm = MockLLMClient(fault_mode="429", fault_after_attempt=1)
    service = ExtractionService(settings, llm)
    text = "Product: Widget\nBrand: KitePeak Sports\nMaterial: Recycled nylon\nPrice: $9"
    result = await service.extract(text)
    assert result.attempts >= 1
    assert llm._attempt >= 2


@pytest.mark.asyncio
async def test_timeout_fault_then_success() -> None:
    settings = Settings(llm_provider="mock", llm_max_retries=3, extract_timeout_seconds=0.2)
    llm = MockLLMClient(fault_mode="timeout", fault_after_attempt=1)
    service = ExtractionService(settings, llm)
    text = "Product: Timeout Test\nBrand: Orbit Sound Lab\nColor: Midnight\nPrice: $1"
    result = await service.extract(text)
    assert result.product.title == "Timeout Test"
    assert llm._attempt >= 2


@pytest.mark.asyncio
async def test_429_raises_when_exhausted() -> None:
    settings = Settings(llm_provider="mock", llm_max_retries=1)
    llm = MockLLMClient(fault_mode="429", fault_after_attempt=99)
    service = ExtractionService(settings, llm)
    with pytest.raises(MockRateLimitError):
        await service.extract("Product: X\nBrand: Y\nPrice: $1")
