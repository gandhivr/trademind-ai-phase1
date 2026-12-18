import asyncio
import os
from typing import AsyncGenerator
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.core.config import settings
settings.ENVIRONMENT = "test"
from app.core.security import get_password_hash
from app.db.init_db import init_db
from app.db.session import get_db
from app.main import app
from app.models.base import Base
import app.models as _all_models
from app.services.market_data.live_price_agent import live_price_agent
from app.services.market_data.price_book import price_book


@pytest.fixture(autouse=True)
def _isolate_live_prices():
    """The Live Price Agent / price book are process-wide; never leak ticks between tests."""
    live_price_agent.reset()
    price_book.clear()
    yield
    live_price_agent.reset()
    price_book.clear()

# Optional: run the suite against a real database (e.g. Postgres, as used in production) with
#   TEST_DATABASE_URL=postgresql://user@host:5432/empty_test_db pytest
# The database must be empty and disposable: every test creates and drops all tables.
_TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")


# In-memory async SQLite engine fixture created per test loop to prevent cross-loop deadlocks
@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    if _TEST_DATABASE_URL:
        from app.core.config import _normalize_postgres_url

        engine = create_async_engine(_normalize_postgres_url(_TEST_DATABASE_URL, "asyncpg"))
    else:
        engine = create_async_engine(
            "sqlite+aiosqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    async with session_factory() as session:
        # Seed initial Indian stocks and demo user
        await init_db(session)
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


from contextlib import asynccontextmanager


@asynccontextmanager
async def _noop_lifespan(app):
    yield


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    # Disable production database lifespan during tests to prevent SQLite concurrency locks
    old_lifespan = app.router.lifespan_context
    app.router.lifespan_context = _noop_lifespan

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

    app.router.lifespan_context = old_lifespan
    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def auth_token(client: AsyncClient) -> str:
    """Returns access token for test user 1."""
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "demo@trademind.ai", "password": "TradeMind2026!"},
    )
    assert resp.status_code == 200
    return resp.json()["data"]["access_token"]


@pytest_asyncio.fixture(scope="function")
async def user2_token(client: AsyncClient, db_session: AsyncSession) -> str:
    """Registers and returns token for user 2 (for strict user isolation tests)."""
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "user2@trademind.ai",
            "password": "Password123!",
            "full_name": "Second Trader",
        },
    )
    assert resp.status_code == 201

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "user2@trademind.ai", "password": "Password123!"},
    )
    assert login_resp.status_code == 200
    return login_resp.json()["data"]["access_token"]


@pytest_asyncio.fixture(scope="function")
async def admin_token(client: AsyncClient) -> str:
    """Returns access token for platform administrator."""
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@trademind.ai", "password": "TradeMindAdmin2026!"},
    )
    assert resp.status_code == 200
    return resp.json()["data"]["access_token"]
