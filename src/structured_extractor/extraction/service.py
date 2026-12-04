"""Extraction orchestration with nested retry budget.

Outer loop (``llm_max_retries``, default 3): validation repair — each failed JSON/
schema attempt triggers a repair re-prompt on the next iteration.

Inner loop (3 transport attempts per outer iteration): exponential backoff with jitter
for retryable transport errors (HTTP 429/5xx, mock rate limits, timeouts).
"""

import asyncio
import json
import time
import uuid

import structlog
from pydantic import ValidationError
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from structured_extractor.config import Settings
from structured_extractor.extraction.parser import (
    format_validation_errors,
    parse_product_json,
)
from structured_extractor.llm.base import LLMClient, LLMCompletionResult
from structured_extractor.llm.minimax import MinimaxAPIError
from structured_extractor.llm.mock import MockRateLimitError
from structured_extractor.llm.prompts import (
    SYSTEM_PROMPT_V1,
    build_repair_prompt,
    build_user_prompt,
)
from structured_extractor.models.product import ExtractResponse, ProductRecord
from structured_extractor.normalization.units import normalize_dimensions

logger = structlog.get_logger()

_TRANSPORT_ATTEMPTS = 3


class ExtractionService:
    def __init__(self, settings: Settings, llm: LLMClient) -> None:
        self.settings = settings
        self.llm = llm

    async def extract(self, text: str, request_id: str | None = None) -> ExtractResponse:
        rid = request_id or str(uuid.uuid4())
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=rid,
            prompt_version=self.settings.prompt_version,
        )
        start = time.perf_counter()
        last_invalid: str | None = None
        last_errors: str | None = None

        for attempt in range(1, self.settings.llm_max_retries + 1):
            user_prompt = (
                build_user_prompt(text)
                if last_errors is None
                else build_repair_prompt(text, last_invalid or "", last_errors)
            )
            try:
                result = await self._complete_with_transport_retries(
                    system_prompt=SYSTEM_PROMPT_V1,
                    user_prompt=user_prompt,
                    attempt=attempt,
                )
            except (MinimaxAPIError, MockRateLimitError, TimeoutError) as exc:
                logger.warning(
                    "extract_failed_transport",
                    attempt=attempt,
                    error_class=exc.__class__.__name__,
                )
                if attempt >= self.settings.llm_max_retries:
                    raise
                continue

            try:
                product = parse_product_json(result.content)
                product = self._post_normalize(product)
                latency_ms = (time.perf_counter() - start) * 1000
                logger.info(
                    "extract_success",
                    attempt=attempt,
                    latency_ms=latency_ms,
                    retries=max(0, attempt - 1),
                    prompt_tokens=result.prompt_tokens,
                    completion_tokens=result.completion_tokens,
                )
                return ExtractResponse(
                    request_id=rid,
                    product=product,
                    provider=self.settings.llm_provider,
                    prompt_version=self.settings.prompt_version,
                    attempts=attempt,
                    latency_ms=latency_ms,
                )
            except (ValidationError, json.JSONDecodeError) as val_exc:
                last_invalid = result.content
                if isinstance(val_exc, ValidationError):
                    last_errors = format_validation_errors(val_exc)
                else:
                    last_errors = f"json_decode: {val_exc}"
                logger.warning(
                    "validation_failed",
                    attempt=attempt,
                    error_class=val_exc.__class__.__name__,
                )
                if attempt >= self.settings.llm_max_retries:
                    raise
                continue

        raise RuntimeError("unreachable")

    async def _complete_with_transport_retries(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        attempt: int,
    ) -> LLMCompletionResult:
        async for transport_try in AsyncRetrying(
            stop=stop_after_attempt(_TRANSPORT_ATTEMPTS),
            wait=wait_exponential_jitter(multiplier=0.3, max=6.0),
            retry=retry_if_exception_type((MinimaxAPIError, MockRateLimitError, TimeoutError)),
            reraise=True,
        ):
            with transport_try:
                sub = transport_try.retry_state.attempt_number
                t0 = time.perf_counter()
                try:
                    out = await asyncio.wait_for(
                        self.llm.complete_json(
                            system_prompt=system_prompt,
                            user_prompt=user_prompt,
                            timeout=self.settings.extract_timeout_seconds,
                        ),
                        timeout=self.settings.extract_timeout_seconds,
                    )
                except TimeoutError as exc:
                    logger.warning(
                        "llm_call_failed",
                        attempt=attempt,
                        transport_sub_attempt=sub,
                        error_class="TimeoutError",
                        latency_ms=(time.perf_counter() - t0) * 1000,
                    )
                    raise TimeoutError("llm_complete_timeout") from exc
                except Exception as exc:
                    logger.warning(
                        "llm_call_failed",
                        attempt=attempt,
                        transport_sub_attempt=sub,
                        error_class=exc.__class__.__name__,
                        latency_ms=(time.perf_counter() - t0) * 1000,
                    )
                    raise
                logger.info(
                    "llm_call_ok",
                    attempt=attempt,
                    transport_sub_attempt=sub,
                    latency_ms=(time.perf_counter() - t0) * 1000,
                    prompt_tokens=out.prompt_tokens,
                    completion_tokens=out.completion_tokens,
                )
                return out
        raise RuntimeError("unreachable")  # for type checker

    def _post_normalize(self, product: ProductRecord) -> ProductRecord:
        data = product.model_dump()
        if product.attributes:
            data["attributes"] = {k.lower(): v.strip() for k, v in product.attributes.items()}
        if product.dimensions:
            data["dimensions"] = normalize_dimensions(product.dimensions).model_dump()
        if product.weight:
            data["weight"] = product.weight.model_dump()
        return ProductRecord.model_validate(data)
