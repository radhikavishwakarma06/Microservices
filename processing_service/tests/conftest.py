
import os
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock

# Configure test database before importing application.
test_database_url = os.environ["TEST_DATABASE_URL"]
os.environ["DATABASE_URL"] = test_database_url

from app.main import app
from app.database import Base, engine, SessionLocal, get_db
from app import models

from httpx import AsyncClient, ASGITransport


@pytest_asyncio.fixture
async def client():
    app.state.redis_pool = AsyncMock()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def setup_test_database():
    await engine.dispose()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    async def override_get_db():
        async with SessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    try:
        yield
    finally:
        app.dependency_overrides.clear()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await engine.dispose()