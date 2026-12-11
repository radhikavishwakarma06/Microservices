import os

import pytest

TEST_DATABASE_URL = os.environ["TEST_DATABASE_URL"]
os.environ["DATABASE_URL"] = TEST_DATABASE_URL


from app.dependencies import get_current_user
from app.main import app
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    app.dependency_overrides[get_current_user] = lambda: {"sub": "1"}

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
