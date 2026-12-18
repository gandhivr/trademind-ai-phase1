import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_watchlist_creation(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    resp = await client.post(
        "/api/v1/watchlist",
        headers=headers,
        json={"name": "EV & Green Energy", "description": "High beta Indian EV momentum"},
    )
    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["name"] == "EV & Green Energy"
    assert data["items_count"] == 0


@pytest.mark.asyncio
async def test_duplicate_watchlist_prevention(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    # First creation
    resp1 = await client.post(
        "/api/v1/watchlist",
        headers=headers,
        json={"name": "Duplicate Test List"},
    )
    assert resp1.status_code == 201

    # Second creation with identical name should fail
    resp2 = await client.post(
        "/api/v1/watchlist",
        headers=headers,
        json={"name": "Duplicate Test List"},
    )
    assert resp2.status_code == 400
    assert "already exists" in resp2.json()["detail"]


@pytest.mark.asyncio
async def test_add_stock_to_watchlist(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    # Create a watchlist
    create_resp = await client.post(
        "/api/v1/watchlist",
        headers=headers,
        json={"name": "Tech Titans"},
    )
    wl_id = create_resp.json()["data"]["id"]

    # Add INFY
    add_resp = await client.post(
        f"/api/v1/watchlist/{wl_id}/items",
        headers=headers,
        json={"symbol": "INFY", "exchange": "NSE", "notes": "Holding above 20 EMA"},
    )
    assert add_resp.status_code == 201
    items = add_resp.json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["stock"]["symbol"] == "INFY"


@pytest.mark.asyncio
async def test_duplicate_watchlist_stock_prevention(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    create_resp = await client.post(
        "/api/v1/watchlist",
        headers=headers,
        json={"name": "Banking Giants"},
    )
    wl_id = create_resp.json()["data"]["id"]

    # Add HDFCBANK first time
    add1 = await client.post(
        f"/api/v1/watchlist/{wl_id}/items",
        headers=headers,
        json={"symbol": "HDFCBANK", "exchange": "NSE"},
    )
    assert add1.status_code == 201

    # Add HDFCBANK second time should be rejected
    add2 = await client.post(
        f"/api/v1/watchlist/{wl_id}/items",
        headers=headers,
        json={"symbol": "HDFCBANK", "exchange": "NSE"},
    )
    assert add2.status_code == 400
    assert "already present" in add2.json()["detail"]


@pytest.mark.asyncio
async def test_watchlist_deletion(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    create_resp = await client.post(
        "/api/v1/watchlist",
        headers=headers,
        json={"name": "To Be Deleted"},
    )
    wl_id = create_resp.json()["data"]["id"]

    del_resp = await client.delete(f"/api/v1/watchlist/{wl_id}", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["success"] is True

    # Verify not found
    get_resp = await client.get(f"/api/v1/watchlist/{wl_id}", headers=headers)
    assert get_resp.status_code == 404


@pytest.mark.asyncio
async def test_user_isolation_on_watchlist(
    client: AsyncClient, auth_token: str, user2_token: str
):
    """Verifies that User 2 cannot access or delete User 1's private watchlist."""
    headers1 = {"Authorization": f"Bearer {auth_token}"}
    headers2 = {"Authorization": f"Bearer {user2_token}"}

    # User 1 creates a private watchlist
    create_resp = await client.post(
        "/api/v1/watchlist",
        headers=headers1,
        json={"name": "User 1 Confidential Watchlist"},
    )
    wl_id = create_resp.json()["data"]["id"]

    # User 2 attempts to view User 1's watchlist -> 404 access denied
    get_resp = await client.get(f"/api/v1/watchlist/{wl_id}", headers=headers2)
    assert get_resp.status_code == 404

    # User 2 attempts to delete User 1's watchlist -> 404 access denied
    del_resp = await client.delete(f"/api/v1/watchlist/{wl_id}", headers=headers2)
    assert del_resp.status_code == 404
