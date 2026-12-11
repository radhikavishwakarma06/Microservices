import time
from app.logger import logger
from fastapi import FastAPI,Depends,Request
from app.routers.job_router import router as job_router

from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, ConsoleSpanExporter

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from fastapi.responses import JSONResponse
from app.database import engine
from contextlib import asynccontextmanager
from arq import create_pool
from arq.connections import RedisSettings
from app.config import settings
import uuid

@asynccontextmanager
async def lifespan(app: FastAPI):

    redis_pool = await create_pool(
        RedisSettings.from_dsn(settings.REDIS_URL)
    
    ) 
    app.state.redis_pool = redis_pool

    yield
    await redis_pool.aclose()


resource = Resource.create({
    "service.name": "processing-service"
})

provider = TracerProvider(resource=resource)

processor = SimpleSpanProcessor(
    ConsoleSpanExporter()
)

provider.add_span_processor(processor)

trace.set_tracer_provider(provider)


app = FastAPI(
    title="Processing Service",
    description="Internal Job Processing Service",
    lifespan=lifespan
)

app.include_router(job_router)
FastAPIInstrumentor.instrument_app(app)

@app.middleware("http")
async def request_tracking_middleware(request: Request, call_next):

    correlation_id = request.headers.get("X-Correlation-ID")
    request_id = request.headers.get("X-Request-ID")

    if not correlation_id:
        correlation_id = str(uuid.uuid4())

    if not request_id:
        request_id = str(uuid.uuid4())

    request.state.correlation_id = correlation_id
    request.state.request_id = request_id

    start_time = time.perf_counter()

    logger.info(
        "request_started",
        extra={
            "event": "request_started",
            "request_id": request_id,
            "correlation_id": correlation_id
        }
    )

    try:
        response = await call_next(request)

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

        logger.info(
            "request_completed",
            extra={
                "event": "request_completed",
                "request_id": request_id,
                "correlation_id": correlation_id,
                "duration_ms": duration_ms
            }
        )

        response.headers["X-Correlation-ID"] = correlation_id
        response.headers["X-Request-ID"] = request_id

        return response

    except Exception:
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

        logger.exception(
            "request_failed",
            extra={
                "event": "request_failed",
                "request_id": request_id,
                "correlation_id": correlation_id,
                "duration_ms": duration_ms
            }
        )

        raise

@app.get("/health")
async def health_check():
    return { 
        "service": "processing",
        "status": "healthy"
    }


@app.get("/ready")
async def readiness_check(request : Request):

    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

        redis_pool = request.app.state.redis_pool
        await redis_pool.ping()

        return {
            "status": "ready",
            "database": "connected",
            "redis" : "connected"
        }

    except Exception:
        logger.exception("readiness_check_failed")

        return JSONResponse(
            status_code=503,
            content={
                "status": "not ready",
                "database": "or redis disconnected"
            }
        )