import uuid
import time
from app.logger import logger

from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, ConsoleSpanExporter
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

from fastapi import FastAPI,Request
from app.routers.job_router import router as job_router
from app.routers.auth_router import router as auth_router
from sqlalchemy import text
from app.database import engine
from fastapi.responses import JSONResponse


resource = Resource.create({
    "service.name": "gateway-service"
})

provider = TracerProvider(resource=resource)

processor = SimpleSpanProcessor(
    ConsoleSpanExporter()
)

provider.add_span_processor(processor)

trace.set_tracer_provider(provider)


app = FastAPI(
    title = "Gateway Service",
    description="Public API Gateway"
)


app.include_router(job_router)
app.include_router(auth_router)

FastAPIInstrumentor.instrument_app(app)
HTTPXClientInstrumentor().instrument()


@app.middleware("http")
async def request_tracking_middleware(request: Request, call_next):

    correlation_id = request.headers.get("X-Correlation-ID")

    if not correlation_id:
        correlation_id = str(uuid.uuid4())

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
        "service" : "getway",
        "status" : "healthy"
    }

@app.get("/ready")
async def readiness_check():

    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

        return {
            "status": "ready",
            "database": "connected"
        }

    except Exception:
        return JSONResponse(
            status_code=503,
            content={
                 "status": "not ready",
                "database": "disconnected"
            }
        )
