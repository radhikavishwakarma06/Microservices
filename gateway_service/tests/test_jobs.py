
import httpx
from unittest.mock import patch, AsyncMock
from fastapi.responses import JSONResponse

from app.config import settings


# Test Case 1: Gateway creates a job successfully
def test_gateway_creates_job_successfully(client):

    mock_response = JSONResponse(
        status_code=201,
        content={
            "id": 101,
            "name": "Test Job",
            "job_type": "email",
            "priority": "high",
            "status": "CREATED"
        }
    )

    with patch(
        "app.routers.job_router.call_processing_service",
        new_callable=AsyncMock,
        return_value=mock_response
    ) as mock_call:

        response = client.post(
            "/api/v1/jobs",
            headers={"Idempotency-Key": "test-key-001"},
            json={
                "name": "Test Job",
                "job_type": "email",
                "priority": "high"
            }
        )

    assert response.status_code == 201
    assert response.json()["id"] == 101
    assert response.json()["status"] == "CREATED"
    mock_call.assert_awaited_once()


# Test Case 2: Processing Service receives internal request
def test_processing_service_receives_internal_request(client):

    job_payload = {
        "name": "Test Job",
        "job_type": "email",
        "priority": "high"
    }

    mock_post = AsyncMock(
        return_value=httpx.Response(
            201,
            json={
                "id": 101,
                "name": "Test Job",
                "job_type": "email",
                "priority": "high",
                "status": "CREATED"
            }
        )
    )

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            self.post = mock_post

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return False

    with patch(
        "app.routers.job_router.httpx.AsyncClient",
        FakeAsyncClient
    ):
        response = client.post(
            "/api/v1/jobs",
            headers={"Idempotency-Key": "test-key-002"},
            json=job_payload
        )

    assert response.status_code == 201
    mock_post.assert_awaited_once()

    call_args = mock_post.await_args

    assert call_args.args[0] == (
        f"{settings.PROCESSING_SERVICE_URL}/internal/v1/jobs"
    )
    assert call_args.kwargs["json"] == job_payload
    assert call_args.kwargs["headers"]["Authorization"] == (
        f"Bearer {settings.SERVICE_TOKEN}"
    )


# Test Case 4: Correlation ID reaches Processing Service
def test_correlation_id_reaches_processing_service(client):

    correlation_id = "test-correlation-123"

    mock_post = AsyncMock(
        return_value=httpx.Response(
            201,
            json={
                "id": 101,
                "name": "Correlation Test",
                "job_type": "email",
                "priority": "high",
                "status": "CREATED"
            }
        )
    )

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            self.post = mock_post

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return False

    with patch(
        "app.routers.job_router.httpx.AsyncClient",
        FakeAsyncClient
    ):
        response = client.post(
            "/api/v1/jobs",
            headers={
                "Idempotency-Key": "test-correlation-key",
                "X-Correlation-ID": correlation_id
            },
            json={
                "name": "Correlation Test",
                "job_type": "email",
                "priority": "high"
            }
        )

    assert response.status_code == 201

    forwarded_headers = mock_post.await_args.kwargs["headers"]
    assert forwarded_headers["X-Correlation-ID"] == correlation_id


# Test Case 5: Gateway handles Processing Service timeout
def test_gateway_handles_processing_timeout(client):

    mock_post = AsyncMock(
        side_effect=httpx.ReadTimeout("Processing service timeout")
    )

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            self.post = mock_post

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return False

    with patch(
        "app.routers.job_router.httpx.AsyncClient",
        FakeAsyncClient
    ):
        response = client.post(
            "/api/v1/jobs",
            headers={"Idempotency-Key": "test-timeout-001"},
            json={
                "name": "Timeout Test",
                "job_type": "email",
                "priority": "high"
            }
        )

    assert response.status_code == 504
    assert response.json()["error"]["code"] == (
        "PROCESSING_SERVICE_TIMEOUT"
    )