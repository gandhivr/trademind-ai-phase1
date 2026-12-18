import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_portfolio(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    resp = await client.post(
        "/api/v1/portfolio",
        headers=headers,
        json={"name": "Alpha Growth Paper Fund", "is_paper_trading": True},
    )
    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["name"] == "Alpha Growth Paper Fund"
    assert float(data["virtual_balance"]) == 1000000.00
    assert data["holdings_count"] == 0


@pytest.mark.asyncio
async def test_add_holding(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    create_p = await client.post(
        "/api/v1/portfolio",
        headers=headers,
        json={"name": "Testing Portfolio"},
    )
    p_id = create_p.json()["data"]["id"]

    # Add 50 shares of RELIANCE at ₹2900.00
    add_resp = await client.post(
        f"/api/v1/portfolio/{p_id}/holdings",
        headers=headers,
        json={
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "quantity": 50,
            "average_buy_price": 2900.00,
            "notes": "Initial breakout entry",
        },
    )
    assert add_resp.status_code == 201
    portfolio = add_resp.json()["data"]
    assert portfolio["holdings_count"] == 1
    holding = portfolio["holdings"][0]
    assert holding["quantity"] == 50
    assert float(holding["average_buy_price"]) == 2900.00
    assert float(holding["invested_value"]) == 50 * 2900.00
    # Virtual balance decreased by cost plus statutory delivery charges
    assert float(portfolio["virtual_balance"]) <= 1000000.00 - (50 * 2900.00)


@pytest.mark.asyncio
async def test_holding_average_cost_calculation(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    create_p = await client.post(
        "/api/v1/portfolio",
        headers=headers,
        json={"name": "Averaging Portfolio"},
    )
    p_id = create_p.json()["data"]["id"]

    # Buy 100 shares of TATAMOTORS at ₹950
    await client.post(
        f"/api/v1/portfolio/{p_id}/holdings",
        headers=headers,
        json={"symbol": "TATAMOTORS", "exchange": "NSE", "quantity": 100, "average_buy_price": 950.00},
    )

    # Buy another 100 shares of TATAMOTORS at ₹1000
    # Expected: 200 shares at avg (100*950 + 100*1000)/200 = 975.00
    second_buy = await client.post(
        f"/api/v1/portfolio/{p_id}/holdings",
        headers=headers,
        json={"symbol": "TATAMOTORS", "exchange": "NSE", "quantity": 100, "average_buy_price": 1000.00},
    )
    assert second_buy.status_code == 201
    holdings = second_buy.json()["data"]["holdings"]
    assert len(holdings) == 1
    assert holdings[0]["quantity"] == 200
    assert float(holdings[0]["average_buy_price"]) == 975.00


@pytest.mark.asyncio
async def test_remove_holding(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    create_p = await client.post(
        "/api/v1/portfolio",
        headers=headers,
        json={"name": "Exit Test Portfolio"},
    )
    p_id = create_p.json()["data"]["id"]

    add_resp = await client.post(
        f"/api/v1/portfolio/{p_id}/holdings",
        headers=headers,
        json={"symbol": "TCS", "exchange": "NSE", "quantity": 10, "average_buy_price": 4100.00},
    )
    holding_id = add_resp.json()["data"]["holdings"][0]["id"]

    del_resp = await client.delete(f"/api/v1/portfolio/{p_id}/holdings/{holding_id}", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["data"]["holdings_count"] == 0


@pytest.mark.asyncio
async def test_user_isolation_on_portfolio(
    client: AsyncClient, auth_token: str, user2_token: str
):
    """Verifies that User 2 cannot access User 1's portfolio or manipulate holdings."""
    headers1 = {"Authorization": f"Bearer {auth_token}"}
    headers2 = {"Authorization": f"Bearer {user2_token}"}

    create_p = await client.post(
        "/api/v1/portfolio",
        headers=headers1,
        json={"name": "User 1 Secret Fund"},
    )
    p_id = create_p.json()["data"]["id"]

    # User 2 tries to access -> 404
    get_resp = await client.get(f"/api/v1/portfolio/{p_id}", headers=headers2)
    assert get_resp.status_code == 404

    # User 2 tries to add holding to User 1's portfolio -> 404
    add_resp = await client.post(
        f"/api/v1/portfolio/{p_id}/holdings",
        headers=headers2,
        json={"symbol": "INFY", "exchange": "NSE", "quantity": 10, "average_buy_price": 1800.00},
    )
    assert add_resp.status_code == 404
