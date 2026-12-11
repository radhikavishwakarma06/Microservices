import httpx
import asyncio
from fastapi import APIRouter, Depends, Request, Header
from fastapi.responses import JSONResponse

from app.dependencies import get_current_user
from app.schemas.job import JobCreate
from app.config import settings


router = APIRouter(
    prefix="/api/v1/jobs",
    tags=["Jobs"]
)


PROCESSING_SERVICE_URL = settings.PROCESSING_SERVICE_URL

timeout = httpx.Timeout(
    connect=2.0,
    read=settings.PROCESSING_TIMEOUT_SECONDS,
    write=5.0,
    pool=5.0
)


def error_response(code: str, message: str, request_id: str, status_code: int):
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "request_id": request_id
            }
        }
    )


def handle_processing_response(response, request_id):

    status_code = response.status_code

    if status_code == 401:
        return error_response(
            "INVALID_INTERNAL_CREDENTIAL",
            "Processing service rejected the internal credentials.",
            request_id,
            401
        )

    if status_code == 403:
        return error_response(
            "CALLER_PERMISSION_DENIED",
            "Caller does not have permission for this operation.",
            request_id,
            403
        )

    if status_code == 404:
        return error_response(
            "JOB_NOT_FOUND",
            "Job not found.",
            request_id,
            404
        )

    if status_code == 409:
        return error_response(
            "IDEMPOTENCY_CONFLICT",
            "Idempotency key was already used with a different payload.",
            request_id,
            409
        )
    
    if status_code == 504:
        return error_response(
            "PROCESSING_SERVICE_TIMEOUT",
            "Processing service did not respond in time.",
            request_id,
            504
    )

    if status_code in (502, 503):
        return error_response(
            "PROCESSING_SERVICE_UNAVAILABLE",
            "Processing service is currently unavailable.",
            request_id,
            status_code
        )

    if status_code >= 500:
        return error_response(
            "PROCESSING_SERVICE_ERROR",
            "Processing service encountered an error.",
            request_id,
            502
        )

    if status_code >= 400:
        return error_response(
            "PROCESSING_SERVICE_ERROR",
            "Processing service rejected the request.",
            request_id,
            status_code
        )
    if status_code == 204:
        return JSONResponse(status_code=204, content=None)

    try:
        content = response.json()
    except ValueError:
        return error_response(
            "INVALID_PROCESSING_RESPONSE",
            "Processing service returned an invalid response.",
            request_id,
            502
        )


    return JSONResponse(
        content=content,
        status_code=status_code
    )


async def call_processing_service(request, method, url, json_data=None,
                                idempotency_key=None,user_id=None):

    request_id = request.state.request_id
    method = method.upper()

    headers = {
        "X-Correlation-ID": request.state.correlation_id,
        "X-Request-ID": request_id,
        "Authorization": f"Bearer {settings.SERVICE_TOKEN}"
    }

    if idempotency_key is not None:
        headers["Idempotency-Key"] = idempotency_key

    if user_id is not None:
        headers["X-User-ID"] = str(user_id)

    max_attempts = 3 if method.upper() == "GET" else 1

    async with httpx.AsyncClient(timeout=timeout) as client:
         for attempt in range(max_attempts):
            try:
                if method == "POST":
                        response = await client.post(
                            url,
                            json=json_data,
                            headers=headers
                        )

                else:
                    response = await client.get(
                    url,
                    headers=headers
                )

                if (
                    method == "GET"
                    and response.status_code in (500, 502, 503, 504)
                    and attempt < max_attempts - 1
                ):
                    await asyncio.sleep(2 ** attempt)
                    continue

                return handle_processing_response(
                    response,
                    request_id
                )

            except httpx.TimeoutException:
                if attempt < max_attempts - 1:
                    await asyncio.sleep(2**attempt)
                    continue

                return error_response(
                "PROCESSING_SERVICE_TIMEOUT",
                "Processing service did not respond in time.",
                request_id,
                504
        )

            except httpx.ConnectError:
                if attempt < max_attempts - 1:
                    await asyncio.sleep(2**attempt)
                    continue

                return error_response(
            "PROCESSING_SERVICE_UNAVAILABLE",
            "Unable to connect to Processing service.",
            request_id,
            503
        )

            except httpx.RequestError:
                return error_response(
            "PROCESSING_SERVICE_ERROR",
            "An error occurred while communicating with Processing service.",
            request_id,
            502
        )



@router.post("")
async def create_job(
    request: Request,
    job: JobCreate,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=1,
        max_length=255
    ),
    _current_user: dict = Depends(get_current_user)
):
    user_id = int(_current_user["sub"])

    return await call_processing_service(
        request,
        "POST",
        f"{PROCESSING_SERVICE_URL}/internal/v1/jobs",
        json_data=job.model_dump(),
        idempotency_key=idempotency_key,
        user_id=user_id
    )


@router.get("/{job_id}")
async def get_job(
    job_id: int,
    request: Request,
    _current_user: dict = Depends(get_current_user)
):

    return await call_processing_service(
        request,
        "GET",
        f"{PROCESSING_SERVICE_URL}/internal/v1/jobs/{job_id}"
    )
