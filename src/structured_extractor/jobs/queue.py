import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from uuid import UUID

import structlog

from structured_extractor.jobs.store import JobStore
from structured_extractor.metrics import metrics
from structured_extractor.models.product import ExtractResponse, JobRecord, JobStatus

logger = structlog.get_logger()

ExtractFn = Callable[[str, str], Awaitable[ExtractResponse]]


class BackgroundJobQueue:
    def __init__(self, store: JobStore, extract_fn: ExtractFn) -> None:
        self.store = store
        self.extract_fn = extract_fn
        self._queue: asyncio.Queue[UUID] = asyncio.Queue()
        self._worker_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        if self._worker_task is None:
            self._worker_task = asyncio.create_task(self._worker_loop())

    async def stop(self) -> None:
        if self._worker_task:
            self._worker_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._worker_task
            self._worker_task = None

    async def enqueue(self, job: JobRecord) -> None:
        await self.store.create(job)
        await self._queue.put(job.id)

    async def _worker_loop(self) -> None:
        while True:
            job_id = await self._queue.get()
            try:
                await self._process(job_id)
            finally:
                self._queue.task_done()

    async def _process(self, job_id: UUID) -> None:
        job = await self.store.get(job_id)
        if job is None:
            return
        job.status = JobStatus.RUNNING
        await self.store.update(job)
        try:
            result = await self.extract_fn(job.text, job.request_id)
            job.result = result
            job.status = JobStatus.COMPLETED
            metrics.inc("jobs_completed_total")
            await self.store.update(job)
            logger.info("job_completed", job_id=str(job_id))
        except Exception as exc:
            job.status = JobStatus.FAILED
            job.error = str(exc)
            metrics.inc("jobs_failed_total")
            await self.store.update(job)
            logger.warning("job_failed", job_id=str(job_id), error=str(exc))
