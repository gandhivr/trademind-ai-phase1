import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_registration(client: AsyncClient):
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "newquant@trademind.ai",
            "password": "SecurePassword2026!",
            "full_name": "Quant Alpha",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["success"] is True
    assert data["data"]["email"] == "newquant@trademind.ai"
    assert data["data"]["role"] == "USER"
    assert "hashed_password" not in data["data"]


@pytest.mark.asyncio
async def test_registration_duplicate_email(client: AsyncClient):
    # Try registering an existing email (demo@trademind.ai is seeded in init_db)
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "demo@trademind.ai",
            "password": "SecurePassword2026!",
            "full_name": "Duplicate Trader",
        },
    )
    assert resp.status_code == 400
    assert "already exists" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient):
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "demo@trademind.ai", "password": "TradeMind2026!"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_invalid_credentials(client: AsyncClient):
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "demo@trademind.ai", "password": "WrongPassword999!"},
    )
    assert resp.status_code == 401
    assert "Invalid email or password" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_unauthorized_access(client: AsyncClient):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_current_user(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    resp = await client.get("/api/v1/auth/me", headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["email"] == "demo@trademind.ai"
    assert data["full_name"] == "Institutional Demo Trader"


@pytest.mark.asyncio
async def test_logout_session_revocation(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    logout_resp = await client.post("/api/v1/auth/logout", headers=headers)
    assert logout_resp.status_code == 200
    assert logout_resp.json()["success"] is True

    # Trying to use revoked token should now fail
    verify_resp = await client.get("/api/v1/auth/me", headers=headers)
    assert verify_resp.status_code == 401
