
import pytest
from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.models import Job


@pytest.mark.asyncio
async def test_processing_service_creates_database_record(
    client,
    setup_test_database
):
    response = await client.post(
        "/internal/v1/jobs",
        headers={
            "Authorization": f"Bearer {settings.SERVICE_TOKEN}",
            "Idempotency-Key": "case6-test-001",
            "X-User-ID": "1"
        },
        json={
            "name": "Database Record Test",
            "job_type": "email",
            "priority": "high"
        }
    )

    assert response.status_code == 201

    response_data = response.json()

    assert response_data["name"] == "Database Record Test"
    assert response_data["job_type"] == "email"
    assert response_data["priority"] == "high"
    assert response_data["status"] == "QUEUED"

    async with SessionLocal() as session:
        result = await session.execute(
            select(Job).where(Job.id == response_data["id"])
        )

        saved_job = result.scalar_one_or_none()

        assert saved_job is not None
        assert saved_job.name == "Database Record Test"
        assert saved_job.job_type == "email"
        assert saved_job.priority == "high"



@pytest.mark.asyncio
async def test_duplicate_idempotency_key_does_not_create_another_job(
    client,
    setup_test_database
):
    headers = {
        "Authorization": f"Bearer {settings.SERVICE_TOKEN}",
        "Idempotency-Key": "case9-duplicate-test",
        "X-User-ID": "1"
    }

    payload = {
        "name": "Duplicate Job Test",
        "job_type": "email",
        "priority": "high"
    }

    response1 = await client.post(
        "/internal/v1/jobs",
        headers=headers,
        json=payload
    )

    response2 = await client.post(
        "/internal/v1/jobs",
        headers=headers,
        json=payload
    )

    assert response1.status_code == 201
    assert response2.status_code == 201

    assert response1.json()["id"] == response2.json()["id"]


    async with SessionLocal() as session:
        result = await session.execute(
            select(Job).where(
                Job.name == "Duplicate Job Test"
            )
        )

        saved_jobs = result.scalars().all()

        assert len(saved_jobs) == 1


@pytest.mark.asyncio
async def test_job_not_found_returns_404(client,setup_test_database):
    response = await client.get(
        "/internal/v1/jobs/999999",
        headers={
            "Authorization": f"Bearer {settings.SERVICE_TOKEN}"
        }
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Job not found"