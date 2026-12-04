import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from structured_extractor.api.routes import router
from structured_extractor.config import get_settings
from structured_extractor.extraction.service import ExtractionService
from structured_extractor.jobs.queue import BackgroundJobQueue
from structured_extractor.jobs.store import JobStore
from structured_extractor.llm.factory import create_llm_client
from structured_extractor.logging_setup import configure_logging
from structured_extractor.metrics import metrics as global_metrics
from structured_extractor.models.product import ExtractResponse


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    os.makedirs("data", exist_ok=True)
    llm = create_llm_client(settings)
    service = ExtractionService(settings, llm)
    store = JobStore(settings.effective_database_url)
    await store.init()

    async def extract_fn(text: str, request_id: str) -> ExtractResponse:
        return await service.extract(text, request_id=request_id)

    queue = BackgroundJobQueue(store, extract_fn)
    await queue.start()

    app.state.settings = settings
    app.state.extraction_service = service
    app.state.job_store = store
    app.state.job_queue = queue
    app.state.metrics = global_metrics

    yield

    await queue.stop()
    await store.engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="Structured Extractor Worker", version="0.1.0", lifespan=lifespan)
    app.include_router(router)
    return app


app = create_app()
