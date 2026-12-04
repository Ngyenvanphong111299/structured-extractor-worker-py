from __future__ import annotations

import statistics

from structured_extractor.llm.base import LLMClient, LLMCompletionResult


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    if len(values) == 1:
        return values[0]
    sorted_vals = sorted(values)
    return float(statistics.quantiles(sorted_vals, n=100, method="inclusive")[p - 1])


class TokenTrackingClient(LLMClient):
    """Delegates to an inner client while aggregating token usage."""

    def __init__(self, inner: LLMClient) -> None:
        self.inner = inner
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.total_tokens = 0
        self.calls = 0

    async def complete_json(self, **kwargs: object) -> LLMCompletionResult:
        self.calls += 1
        result = await self.inner.complete_json(**kwargs)
        pt = result.prompt_tokens or 0
        ct = result.completion_tokens or 0
        tt = result.total_tokens if result.total_tokens is not None else pt + ct
        self.prompt_tokens += pt
        self.completion_tokens += ct
        self.total_tokens += tt
        return result
