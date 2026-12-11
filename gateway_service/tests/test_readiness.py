
from unittest.mock import patch


def test_readiness_check(client):
    response = client.get("/ready")

    assert response.status_code == 200

    assert response.json() == {
        "status": "ready",
        "database": "connected"
    }


class FailingConnection:
    async def __aenter__(self):
        raise Exception("Database unavailable")

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False


class FailingEngine:
    def connect(self):
        return FailingConnection()


def test_readiness_fails_when_database_unavailable(client):
    with patch("app.main.engine", FailingEngine()):
        response = client.get("/ready")

    assert response.status_code == 503

    assert response.json() == {
        "status": "not ready",
        "database": "disconnected"
    }