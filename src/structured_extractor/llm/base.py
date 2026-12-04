from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class LLMCompletionResult:
    content: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


class LLMClient(ABC):
    @abstractmethod
    async def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        timeout: float,
    ) -> LLMCompletionResult:
        """Return message content expected to be a JSON object string."""
