import json
import hashlib
from fastapi import APIRouter, Depends,HTTPException,Request,Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.logger import logger
from app.dependencies import verify_service_token
from app.database import get_db
from app.models import Job,IdempotencyRecord
from app.schemas import JobCreate, JobResponse
from opentelemetry import trace, propagate

router = APIRouter(
    prefix="/internal/v1/jobs",
    tags=["Jobs"]
)
tracer = trace.get_tracer(__name__)

async def enqueue_job_safely(
    job: Job,
    redis_pool,
    db: AsyncSession
):
    if job.status == "CREATED":
        job.status = "QUEUED"
        await db.commit()
        await db.refresh(job)

    if job.status == "QUEUED":

        trace_context = {}
        propagate.inject(trace_context)

        with tracer.start_as_current_span("arq.enqueue_job") as span:

            trace_context = {}
            propagate.inject(trace_context)
            
            span.set_attribute("job.id", job.id)
            span.set_attribute("job.type", job.job_type)

            await redis_pool.enqueue_job(
                "process_job",
                job.id,
                trace_context,
                _job_id=f"process_job:{job.id}"
            )


@router.post("", response_model=JobResponse, status_code=201,
            dependencies=[Depends(verify_service_token)])


async def create_job(
    job_data: JobCreate,
    request: Request,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=1,
        max_length=255
    ),
    user_id: int = Header(..., alias="X-User-ID", gt=0),

    db: AsyncSession = Depends(get_db)
):
    redis_pool = request.app.state.redis_pool
    payload = json.dumps(
        job_data.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":")
    )

    payload_hash = hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()

    result = await db.execute(
        select(IdempotencyRecord).where(
            IdempotencyRecord.user_id == user_id,
            IdempotencyRecord.idempotency_key == idempotency_key
        )
    )

    existing_record = result.scalar_one_or_none()
    if existing_record:
        if existing_record.payload_hash != payload_hash:
            raise HTTPException(
                status_code=409,
                detail="Idempotency key already used with a different payload"
            )

        job_result = await db.execute(
            select(Job).where(Job.id == existing_record.job_id)
        )

        existing_job = job_result.scalar_one_or_none()

        if existing_job is None:
            raise HTTPException(
                status_code=404,
                detail="Previously created job not found"
            )

        await enqueue_job_safely(existing_job, redis_pool, db)
        return existing_job


    new_job = Job(
        name=job_data.name,
        job_type=job_data.job_type,
        priority=job_data.priority,
        status="CREATED"
    )

    db.add(new_job)

    try : 
        await db.flush()

        idempotency_record = IdempotencyRecord(
            user_id=user_id,
            idempotency_key=idempotency_key,
            payload_hash=payload_hash,
            job_id=new_job.id
        )

        db.add(idempotency_record)

        await db.commit()
        await db.refresh(new_job)
    
    except IntegrityError:

        await db.rollback()

        result = await db.execute(
            select(IdempotencyRecord).where(
                IdempotencyRecord.user_id == user_id,
                IdempotencyRecord.idempotency_key == idempotency_key
            )
        )

        existing_record = result.scalar_one_or_none()

        if existing_record is None:
            raise

        if existing_record.payload_hash != payload_hash:
            raise HTTPException(
                status_code=409,
                detail="Idempotency key already used with a different payload"
            )

        job_result = await db.execute(
            select(Job).where(Job.id == existing_record.job_id)
        )

        existing_job = job_result.scalar_one_or_none()

        if existing_job is None:
            raise HTTPException(
                status_code=404,
                detail="Previously created job not found"
            )

        await enqueue_job_safely(existing_job, redis_pool, db)
        return existing_job

    await enqueue_job_safely(new_job, redis_pool, db)
    logger.info(
    "job_created",
    extra={
        "event": "job_created",
        "request_id": request.state.request_id,
        "correlation_id": request.state.correlation_id,
        "job_id": str(new_job.id)
    }
)
    return new_job


@router.get("/{job_id}", response_model=JobResponse,
            dependencies=[Depends(verify_service_token)])

async def get_job(
    job_id: int,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(Job).where(Job.id == job_id)
    )

    job = result.scalar_one_or_none()

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    return job
