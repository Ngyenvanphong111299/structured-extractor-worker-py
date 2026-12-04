from structured_extractor.config import Settings
from structured_extractor.llm.base import LLMClient
from structured_extractor.llm.minimax import MinimaxLLMClient
from structured_extractor.llm.mock import MockLLMClient


def create_llm_client(settings: Settings, *, fault_mode: str | None = None) -> LLMClient:
    provider = settings.llm_provider.lower()
    if provider == "mock":
        return MockLLMClient(fault_mode=fault_mode)
    if provider == "minimax":
        if not settings.minimax_api_key:
            raise ValueError("MINIMAX_API_KEY must be set when LLM_PROVIDER=minimax")
        return MinimaxLLMClient(
            api_key=settings.minimax_api_key,
            base_url=settings.minimax_base_url,
            model=settings.minimax_model,
        )
    raise ValueError(f"Unknown LLM_PROVIDER: {settings.llm_provider}")
