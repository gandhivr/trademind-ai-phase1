import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_prediction_placeholder_contract(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    resp = await client.post(
        "/api/v1/predictions/analyze",
        headers=headers,
        json={
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "horizon": "SWING",
            "parameters": {"lookback_days": 90},
        },
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["symbol"] == "RELIANCE"
    assert data["exchange"] == "NSE"
    assert data["forecast_horizon"] == "SWING"
    assert float(data["current_price"]) > 0

    # Ensure explicit status and not-implemented message as mandated
    assert data["status"] == "PENDING_MODEL_INTEGRATION"
    assert "pending" in data["message"].lower() or "disabled" in data["message"].lower()
    assert data["expected_return"] is None


@pytest.mark.asyncio
async def test_prediction_stock_not_found(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    resp = await client.post(
        "/api/v1/predictions/analyze",
        headers=headers,
        json={
            "symbol": "INVALIDSTOCK_XYZ",
            "exchange": "NSE",
            "horizon": "INTRADAY",
        },
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_prediction_history(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}
    # Analyze a stock first
    await client.post(
        "/api/v1/predictions/analyze",
        headers=headers,
        json={"symbol": "TCS", "exchange": "NSE", "horizon": "SWING"},
    )

    # Check history
    resp = await client.get("/api/v1/predictions/history", headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) >= 1
    assert data[0]["symbol"] in ["TCS", "RELIANCE"]
