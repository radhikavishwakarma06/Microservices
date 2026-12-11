import pytest

@pytest.mark.asyncio
async def test_invalid_service_credential(client):

    response = await client.post(
        "/internal/v1/jobs",
        headers={
            "Authorization": "Bearer invalid-test-token",
            "Idempotency-Key": "test-auth-001",
            "X-User-ID": "1"
        },
        json={
            "name": "Authentication Test",
            "job_type": "email",
            "priority": "high"
        }
    )

    assert response.status_code == 401
    assert response.json() == {
        "detail": "Invalid service token"
    }