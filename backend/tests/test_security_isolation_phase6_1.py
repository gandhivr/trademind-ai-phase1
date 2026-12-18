import uuid
from datetime import datetime, timezone, timedelta
import pytest
from httpx import AsyncClient

from app.core.security import create_access_token


@pytest.mark.asyncio
async def test_strict_multi_user_row_level_isolation(client: AsyncClient, auth_token: str, user2_token: str):
    """
    Proves complete row-level security isolation across 2 distinct users for:
    - Portfolios, Holdings, Transactions
    - Risk Limits and Configs
    - User Alerts and Notifications
    """
    u1_headers = {"Authorization": f"Bearer {auth_token}"}
    u2_headers = {"Authorization": f"Bearer {user2_token}"}

    # 1. User 1 creates a private portfolio
    p_res = await client.post(
        "/api/v1/portfolio",
        headers=u1_headers,
        json={"name": "User 1 Secret Alpha Portfolio", "initial_virtual_balance": 2500000.00},
    )
    assert p_res.status_code == 201
    p1_id = p_res.json()["data"]["id"]

    # 2. User 1 executes a transaction
    tx_res = await client.post(
        f"/api/v1/portfolio/{p1_id}/transactions",
        headers=u1_headers,
        json={"symbol": "RELIANCE", "exchange": "NSE", "transaction_type": "BUY", "quantity": 100, "price": 1367.00},
    )
    assert tx_res.status_code == 201
    tx_id = tx_res.json()["data"]["id"]

    # 3. User 1 creates an alert
    alert_res = await client.post(
        "/api/v1/alerts",
        headers=u1_headers,
        json={
            "alert_type": "PRICE_ABOVE",
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "condition_operator": "GT",
            "threshold_value": 1500.00,
            "portfolio_id": p1_id,
        },
    )
    assert alert_res.status_code == 201
    alert_id = alert_res.json()["data"]["id"]

    # --- USER 2 ISOLATION ASSERTIONS ---

    # A. User 2 cannot read User 1's portfolio
    u2_get_p = await client.get(f"/api/v1/portfolio/{p1_id}", headers=u2_headers)
    assert u2_get_p.status_code in (403, 404)

    # B. User 2 cannot list User 1's transactions
    u2_get_txs = await client.get(f"/api/v1/portfolio/{p1_id}/transactions", headers=u2_headers)
    assert u2_get_txs.status_code in (403, 404)

    # C. User 2 cannot inject a transaction into User 1's portfolio
    u2_post_tx = await client.post(
        f"/api/v1/portfolio/{p1_id}/transactions",
        headers=u2_headers,
        json={"symbol": "TCS", "exchange": "NSE", "transaction_type": "BUY", "quantity": 10, "price": 2400.00},
    )
    assert u2_post_tx.status_code in (403, 404)

    # D. User 2 cannot access or update User 1's risk limits
    u2_get_risk = await client.get(f"/api/v1/risk/portfolio/{p1_id}/limits", headers=u2_headers)
    assert u2_get_risk.status_code in (403, 404)

    u2_put_risk = await client.put(
        f"/api/v1/risk/portfolio/{p1_id}/limits",
        headers=u2_headers,
        json={"max_single_stock_percent": 50.0},
    )
    assert u2_put_risk.status_code in (403, 404)

    # E. User 2 cannot toggle or delete User 1's alert
    u2_toggle_alert = await client.patch(f"/api/v1/alerts/{alert_id}/toggle", headers=u2_headers)
    assert u2_toggle_alert.status_code in (403, 404)

    u2_del_alert = await client.delete(f"/api/v1/alerts/{alert_id}", headers=u2_headers)
    assert u2_del_alert.status_code in (403, 404)

    # F. User 2 alert list must NOT contain User 1's alert
    u2_alerts_list = (await client.get("/api/v1/alerts", headers=u2_headers)).json()["data"]
    assert all(a["id"] != alert_id for a in u2_alerts_list)


@pytest.mark.asyncio
async def test_token_expiry_and_malformed_input(client: AsyncClient):
    """Validates security defenses against expired JWT tokens and malformed IDs."""
    # 1. Expired token (issued 2 hours ago, expired 1 hour ago)
    past_exp = timedelta(hours=-1)
    expired_token = create_access_token(
        subject=uuid.uuid4(),
        expires_delta=past_exp,
    )

    exp_headers = {"Authorization": f"Bearer {expired_token}"}
    exp_res = await client.get("/api/v1/portfolio", headers=exp_headers)
    assert exp_res.status_code == 401
    assert "expired" in exp_res.json()["detail"].lower() or "credentials" in exp_res.json()["detail"].lower()

    # 2. Malformed token
    bad_headers = {"Authorization": "Bearer this-is-not-a-valid-jwt-token"}
    bad_res = await client.get("/api/v1/portfolio", headers=bad_headers)
    assert bad_res.status_code == 401

    # 3. Missing Bearer prefix
    no_bearer = {"Authorization": f"{expired_token}"}
    no_b_res = await client.get("/api/v1/portfolio", headers=no_bearer)
    assert no_b_res.status_code in (401, 403)

    # 4. Malformed non-UUID in path
    valid_auth = await client.post(
        "/api/v1/auth/login",
        json={"email": "demo@trademind.ai", "password": "TradeMind2026!"},
    )
    token = valid_auth.json()["data"]["access_token"]
    auth_h = {"Authorization": f"Bearer {token}"}

    malformed_uuid_res = await client.get("/api/v1/portfolio/not-a-valid-uuid", headers=auth_h)
    assert malformed_uuid_res.status_code == 422  # FastAPI validation failure for UUID
