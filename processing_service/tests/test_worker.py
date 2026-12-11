
import pytest
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Job
from app.worker import process_job


@pytest.mark.asyncio
async def test_worker_changes_job_status_to_completed(
    setup_test_database
):
    async with SessionLocal() as session:
        job = Job(
            name="Worker Completion Test",
            job_type="email",
            priority="high",
            status="QUEUED"
        )

        session.add(job)
        await session.commit()
        await session.refresh(job)

        job_id = job.id

    await process_job(
        {"job_try": 1},
        job_id
    )

    async with SessionLocal() as session:
        result = await session.execute(
            select(Job).where(Job.id == job_id)
        )

        saved_job = result.scalar_one_or_none()

        assert saved_job is not None
        assert saved_job.status == "COMPLETED"



@pytest.mark.asyncio
async def test_worker_changes_job_status_to_failed(
    setup_test_database,
    monkeypatch
):
    async with SessionLocal() as session:
        job = Job(
            name="Worker Failure Test",
            job_type="email",
            priority="high",
            status="QUEUED"
        )

        session.add(job)
        await session.commit()
        await session.refresh(job)

        job_id = job.id

    async def failing_sleep(seconds):
        raise RuntimeError("Simulated processing failure")

    monkeypatch.setattr(
        "app.worker.asyncio.sleep",
        failing_sleep
    )

    with pytest.raises(RuntimeError):
        await process_job(
            {"job_try": 3},
            job_id
        )

    async with SessionLocal() as session:
        result = await session.execute(
            select(Job).where(Job.id == job_id)
        )

        saved_job = result.scalar_one_or_none()

        assert saved_job is not None
        assert saved_job.status == "FAILED"