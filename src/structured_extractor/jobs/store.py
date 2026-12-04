import json
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import DateTime, String, Text, select
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from structured_extractor.models.product import ExtractResponse, JobRecord, JobStatus


class Base(DeclarativeBase):
    pass


class JobRow(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    request_id: Mapped[str] = mapped_column(String(64))
    text: Mapped[str] = mapped_column(Text)
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class JobStore:
    def __init__(self, database_url: str) -> None:
        self.engine: AsyncEngine = create_async_engine(database_url, echo=False)
        self.session_factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def init(self) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def create(self, job: JobRecord) -> JobRecord:
        now = datetime.now(UTC)
        row = JobRow(
            id=str(job.id),
            status=job.status.value,
            request_id=job.request_id,
            text=job.text,
            result_json=None,
            error=None,
            created_at=now,
            updated_at=now,
        )
        async with self.session_factory() as session:
            session.add(row)
            await session.commit()
        return job

    async def get(self, job_id: UUID) -> JobRecord | None:
        async with self.session_factory() as session:
            row = await session.get(JobRow, str(job_id))
            if row is None:
                return None
            return _row_to_record(row)

    async def update(self, job: JobRecord) -> None:
        now = datetime.now(UTC)
        result_json = job.result.model_dump_json() if job.result else None
        async with self.session_factory() as session:
            row = await session.get(JobRow, str(job.id))
            if row is None:
                raise KeyError(job.id)
            row.status = job.status.value
            row.result_json = result_json
            row.error = job.error
            row.updated_at = now
            await session.commit()


def _row_to_record(row: JobRow) -> JobRecord:
    result = None
    if row.result_json:
        result = ExtractResponse.model_validate(json.loads(row.result_json))
    return JobRecord(
        id=UUID(row.id),
        status=JobStatus(row.status),
        request_id=row.request_id,
        text=row.text,
        result=result,
        error=row.error,
    )


async def job_exists(store: JobStore, job_id: UUID) -> bool:
    async with store.session_factory() as session:
        q = await session.execute(select(JobRow.id).where(JobRow.id == str(job_id)))
        return q.scalar_one_or_none() is not None
