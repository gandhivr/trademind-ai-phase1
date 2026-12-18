import pytest
import uuid
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_portfolio_create_update_archive_flow(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}

    # 1. Create Portfolio with INR base currency
    res = await client.post(
        "/api/v1/portfolio",
        headers=headers,
        json={
            "name": "Phase 6 Core Growth Fund",
            "description": "Multi-asset equity long portfolio",
            "is_paper_trading": True,
            "initial_virtual_balance": 500000.00,
            "base_currency": "INR",
        },
    )
    assert res.status_code == 201
    p_data = res.json()["data"]
    p_id = p_data["id"]
    assert p_data["name"] == "Phase 6 Core Growth Fund"
    assert p_data["base_currency"] == "INR"
    assert float(p_data["cash_balance"]) == 500000.00
    assert p_data["is_archived"] is False

    # 2. Update Portfolio
    up_res = await client.put(
        f"/api/v1/portfolio/{p_id}",
        headers=headers,
        json={"name": "Phase 6 Elite Fund", "description": "Renamed description"},
    )
    assert up_res.status_code == 200
    assert up_res.json()["data"]["name"] == "Phase 6 Elite Fund"

    # 3. Archive Portfolio
    arch_res = await client.post(
        f"/api/v1/portfolio/{p_id}/archive?archive=true",
        headers=headers,
    )
    assert arch_res.status_code == 200
    assert arch_res.json()["data"]["is_archived"] is True

    # 4. Attempting to record transaction in archived portfolio should fail
    fail_tx = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "transaction_type": "BUY",
            "quantity": 10,
            "price": 2500.00,
        },
    )
    assert fail_tx.status_code == 400
    assert "archived" in fail_tx.json()["detail"].lower()

    # 5. Restore Portfolio
    rest_res = await client.post(
        f"/api/v1/portfolio/{p_id}/archive?archive=false",
        headers=headers,
    )
    assert rest_res.status_code == 200
    assert rest_res.json()["data"]["is_archived"] is False


@pytest.mark.asyncio
async def test_portfolio_transactions_and_accounting(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}

    create_p = await client.post(
        "/api/v1/portfolio",
        headers=headers,
        json={"name": "Accounting Audit Portfolio", "initial_virtual_balance": 500000.00},
    )
    p_id = create_p.json()["data"]["id"]

    # 1. Buy 50 shares of TCS at ₹4000.00
    buy1 = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "TCS",
            "exchange": "NSE",
            "transaction_type": "BUY",
            "quantity": 50,
            "price": 4000.00,
            "notes": "Tranche 1",
        },
    )
    assert buy1.status_code == 201
    tx1_data = buy1.json()["data"]
    assert tx1_data["transaction_type"] == "BUY"
    assert tx1_data["quantity"] == 50
    assert float(tx1_data["price"]) == 4000.00
    # Statutory fees should be calculated
    assert float(tx1_data["total_charges"]) > 0
    assert float(tx1_data["stt"]) > 0

    # 2. Buy another 50 shares of TCS at ₹4200.00
    # Average cost expected: (50*4000 + 50*4200)/100 = 4100.00
    buy2 = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "TCS",
            "exchange": "NSE",
            "transaction_type": "BUY",
            "quantity": 50,
            "price": 4200.00,
            "notes": "Tranche 2",
        },
    )
    assert buy2.status_code == 201

    # Check holding
    p_check = await client.get(f"/api/v1/portfolio/{p_id}", headers=headers)
    holdings = p_check.json()["data"]["holdings"]
    assert len(holdings) == 1
    assert holdings[0]["quantity"] == 100
    assert float(holdings[0]["average_buy_price"]) == 4100.00

    # 3. Partial exit: Sell 40 shares of TCS at ₹4500.00
    # Realized gross PnL: (4500 - 4100) * 40 = 16000.00
    sell1 = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "TCS",
            "exchange": "NSE",
            "transaction_type": "SELL",
            "quantity": 40,
            "price": 4500.00,
            "notes": "Book 40% profit",
        },
    )
    assert sell1.status_code == 201
    tx_sell_data = sell1.json()["data"]
    assert tx_sell_data["transaction_type"] == "SELL"
    # Net realized PnL = Gross - Total Charges
    assert float(tx_sell_data["realized_pnl"]) > 15000.00

    # Remaining holding: 60 shares
    p_check2 = await client.get(f"/api/v1/portfolio/{p_id}", headers=headers)
    holdings2 = p_check2.json()["data"]["holdings"]
    assert len(holdings2) == 1
    assert holdings2[0]["quantity"] == 60
    assert float(holdings2[0]["average_buy_price"]) == 4100.00

    # 4. Attempting to sell more than available (e.g. 100 shares when only 60 held)
    oversell = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "TCS",
            "exchange": "NSE",
            "transaction_type": "SELL",
            "quantity": 100,
            "price": 4500.00,
        },
    )
    assert oversell.status_code == 400
    assert "exceeds available holdings" in oversell.json()["detail"].lower()

    # 5. Fetch transactions list
    tx_list = await client.get(f"/api/v1/portfolio/{p_id}/transactions", headers=headers)
    assert tx_list.status_code == 200
    txs = tx_list.json()["data"]
    assert len(txs) == 3


@pytest.mark.asyncio
async def test_portfolio_allocation_and_performance(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}

    create_p = await client.post(
        "/api/v1/portfolio",
        headers=headers,
        json={"name": "Allocation Audit Portfolio", "initial_virtual_balance": 500000.00},
    )
    p_id = create_p.json()["data"]["id"]

    # Buy INFY and TATAMOTORS
    await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={"symbol": "INFY", "exchange": "NSE", "transaction_type": "BUY", "quantity": 50, "price": 1500.00},
    )
    await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={"symbol": "TATAMOTORS", "exchange": "NSE", "transaction_type": "BUY", "quantity": 100, "price": 900.00},
    )

    # 1. Allocation API
    alloc_resp = await client.get(f"/api/v1/portfolio/{p_id}/allocation", headers=headers)
    assert alloc_resp.status_code == 200
    alloc = alloc_resp.json()["data"]
    assert len(alloc["by_stock"]) == 2
    assert len(alloc["by_sector"]) >= 1
    assert float(alloc["cash_percent"]) > 0
    assert float(alloc["invested_percent"]) > 0

    # 2. Performance API
    perf_resp = await client.get(f"/api/v1/portfolio/{p_id}/performance", headers=headers)
    assert perf_resp.status_code == 200
    perf = perf_resp.json()["data"]
    assert float(perf["total_portfolio_value"]) > 0
    assert float(perf["cash_balance"]) > 0


@pytest.mark.asyncio
async def test_portfolio_user_isolation(client: AsyncClient, auth_token: str):
    headers_user1 = {"Authorization": f"Bearer {auth_token}"}

    # User 1 creates portfolio
    p_res = await client.post(
        "/api/v1/portfolio",
        headers=headers_user1,
        json={"name": "User 1 Secret Fund"},
    )
    p_id = p_res.json()["data"]["id"]

    # Register and login User 2
    user2_email = f"user2_{uuid.uuid4().hex[:6]}@example.com"
    await client.post(
        "/api/v1/auth/register",
        json={"email": user2_email, "password": "User2Password123!", "full_name": "User Two"},
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": user2_email, "password": "User2Password123!"},
    )
    token2 = login_res.json()["data"]["access_token"]
    headers_user2 = {"Authorization": f"Bearer {token2}"}

    # User 2 attempting to view or modify User 1's portfolio must fail with 404
    get_fail = await client.get(f"/api/v1/portfolio/{p_id}", headers=headers_user2)
    assert get_fail.status_code == 404

    tx_fail = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers_user2,
        json={"symbol": "INFY", "exchange": "NSE", "transaction_type": "BUY", "quantity": 10, "price": 1500.00},
    )
    assert tx_fail.status_code == 404

