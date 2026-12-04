from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse

from structured_extractor.metrics import metrics
from structured_extractor.models.product import (
    ExtractRequest,
    ExtractResponse,
    JobRecord,
    JobStatus,
)

router = APIRouter()


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/metrics", response_class=PlainTextResponse)
async def get_metrics(request: Request) -> PlainTextResponse:
    reg = request.app.state.metrics
    return PlainTextResponse(reg.prometheus_text(), media_type="text/plain; version=0.0.4")


@router.post("/extract", response_model=ExtractResponse)
async def extract_sync(body: ExtractRequest, request: Request) -> ExtractResponse:
    service = request.app.state.extraction_service
    metrics.inc("extract_requests_total")
    rid = body.request_id or str(uuid4())
    try:
        out: ExtractResponse = await service.extract(body.text, request_id=rid)
        metrics.inc("extract_success_total")
        return out
    except Exception:
        metrics.inc("extract_failure_total")
        raise


@router.post("/jobs", response_model=JobRecord, status_code=202)
async def create_job(body: ExtractRequest, request: Request) -> JobRecord:
    queue = request.app.state.job_queue
    rid = body.request_id or str(uuid4())
    job = JobRecord(
        request_id=rid,
        text=body.text,
        status=JobStatus.PENDING,
    )
    metrics.inc("jobs_created_total")
    await queue.enqueue(job)
    return job


@router.get("/jobs/{job_id}", response_model=JobRecord)
async def get_job(job_id: UUID, request: Request) -> JobRecord:
    store = request.app.state.job_store
    job: JobRecord | None = await store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return job
