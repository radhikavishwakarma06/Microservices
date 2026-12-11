
import asyncio
import time
from app.logger import logger
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Job
from arq.connections import RedisSettings
from arq import Retry
from app.config import settings

from opentelemetry import trace, propagate
from opentelemetry.context import attach, detach
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, ConsoleSpanExporter


resource = Resource.create({
    "service.name": "arq-worker"
})

provider = TracerProvider(resource=resource)

processor = SimpleSpanProcessor(
    ConsoleSpanExporter()
)

provider.add_span_processor(processor)

trace.set_tracer_provider(provider)

tracer = trace.get_tracer(__name__)


async def process_job(
    ctx,
    job_id: int,
    trace_context: dict | None = None
):
    extracted_context = propagate.extract(trace_context or {})

    token = attach(extracted_context)

    try:
        with tracer.start_as_current_span("arq.process_job") as span:

            span.set_attribute("job.operation", "background_processing")

            await _process_job(ctx, job_id)

    finally:
        detach(token)





async def _process_job(ctx, job_id: int):

    async with SessionLocal() as db:
        try:

            start_time = time.perf_counter()

            logger.info(
                "job_started",
                extra={
                    "event": "job_started",
                    "job_id": str(job_id)
                }
            )

            result = await db.execute(
                select(Job).where(Job.id == job_id)
            )

            job = result.scalar_one_or_none()

            if job is None:
                return

            job.status = "PROCESSING"
            await db.commit()

            await asyncio.sleep(5)

            job.status = "COMPLETED"
            await db.commit()

            duration_ms = round(
                (time.perf_counter() - start_time) * 1000, 2
            )

            logger.info(
                "job_completed",
                extra={
                    "event": "job_completed",
                    "job_id": str(job_id),
                    "duration_ms": duration_ms
                }
            )

            

        except Exception:
            duration_ms = round(
                    (time.perf_counter() - start_time) * 1000, 2
                )

            logger.exception(
                    "job_attempt_failed",
                    extra={
                        "event": "job_attempt_failed",
                        "job_id": str(job_id),
                        "duration_ms": duration_ms
                    }
                )
            await db.rollback()

            if ctx["job_try"] >= 3:

                result = await db.execute(
                    select(Job).where(Job.id == job_id)
                )

                job = result.scalar_one_or_none()

                if job is not None:
                    job.status = "FAILED"
                    await db.commit()

                    logger.error(
                        "job_failed",
                        extra={
                            "event": "job_failed",
                            "job_id": str(job_id)
                        }
                    )


                raise

            raise Retry(defer=5)


class WorkerSettings:

    functions = [process_job]

    redis_settings = RedisSettings.from_dsn(
        settings.REDIS_URL
    )

    max_jobs = settings.ARQ_MAX_JOBS
    job_timeout = settings.ARQ_JOB_TIMEOUT

    max_tries = 3