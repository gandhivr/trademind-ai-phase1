import pytest
import uuid
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_alert_crud_and_toggle(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}

    # 1. Create Price Alert
    create_res = await client.post(
        "/api/v1/alerts",
        headers=headers,
        json={
            "alert_type": "PRICE_ABOVE",
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "condition_operator": "GT",
            "threshold_value": 3000.00,
            "cooldown_minutes": 30,
            "notes": "Breakout above 3000",
        },
    )
    assert create_res.status_code == 201
    alert = create_res.json()["data"]
    alert_id = alert["id"]
    assert alert["symbol"] == "RELIANCE"
    assert alert["status"] == "ACTIVE"
    assert alert["cooldown_minutes"] == 30

    # 2. Get Alerts List
    list_res = await client.get("/api/v1/alerts", headers=headers)
    assert list_res.status_code == 200
    alerts = list_res.json()["data"]
    assert len(alerts) >= 1

    # 3. Update Alert
    up_res = await client.put(
        f"/api/v1/alerts/{alert_id}",
        headers=headers,
        json={"threshold_value": 3050.00, "cooldown_minutes": 45},
    )
    assert up_res.status_code == 200
    assert float(up_res.json()["data"]["threshold_value"]) == 3050.00
    assert up_res.json()["data"]["cooldown_minutes"] == 45

    # 4. Toggle Alert Status to PAUSED
    tog_res = await client.patch(f"/api/v1/alerts/{alert_id}/toggle", headers=headers)
    assert tog_res.status_code == 200
    assert tog_res.json()["data"]["status"] == "PAUSED"

    # Toggle back to ACTIVE
    tog_res2 = await client.patch(f"/api/v1/alerts/{alert_id}/toggle", headers=headers)
    assert tog_res2.status_code == 200
    assert tog_res2.json()["data"]["status"] == "ACTIVE"

    # 5. Delete Alert
    del_res = await client.delete(f"/api/v1/alerts/{alert_id}", headers=headers)
    assert del_res.status_code == 200

    # Verify deleted
    get_del = await client.get(f"/api/v1/alerts/{alert_id}", headers=headers)
    assert get_del.status_code == 404


@pytest.mark.asyncio
async def test_alert_evaluation_cooldown_and_notifications(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}

    # 1. Create an alert guaranteed to trigger: RELIANCE price > 100.00
    c_res = await client.post(
        "/api/v1/alerts",
        headers=headers,
        json={
            "alert_type": "PRICE_ABOVE",
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "condition_operator": "GT",
            "threshold_value": 100.00,
            "cooldown_minutes": 60,
        },
    )
    alert_id = c_res.json()["data"]["id"]

    # 2. Trigger Evaluation Cycle
    eval_res = await client.post("/api/v1/alerts/evaluate", headers=headers)
    assert eval_res.status_code == 200
    res_data = eval_res.json()["data"]
    assert res_data["evaluated_count"] >= 1
    assert res_data["triggered_count"] >= 1

    # 3. Check Notification Center: Notification must have been delivered
    notif_res = await client.get("/api/v1/notifications", headers=headers)
    assert notif_res.status_code == 200
    n_data = notif_res.json()["data"]
    assert n_data["unread_count"] >= 1
    notifs = n_data["notifications"]
    assert len(notifs) >= 1
    latest_n = notifs[0]
    assert "PRICE_ABOVE" in latest_n["title"] or "Alert Triggered" in latest_n["title"]
    assert latest_n["is_read"] is False

    # 4. Immediate second evaluation cycle must NOT trigger again due to cooldown
    eval_res2 = await client.post("/api/v1/alerts/evaluate", headers=headers)
    assert eval_res2.status_code == 200
    assert eval_res2.json()["data"]["triggered_count"] == 0

    # 5. Check Alert Trigger History
    hist_res = await client.get(f"/api/v1/alerts/history?alert_id={alert_id}", headers=headers)
    assert hist_res.status_code == 200
    hist = hist_res.json()["data"]
    assert len(hist) >= 1

    # 6. Mark single notification as read
    read_res = await client.patch(f"/api/v1/notifications/{latest_n['id']}/read", headers=headers)
    assert read_res.status_code == 200
    assert read_res.json()["data"]["is_read"] is True

    # 7. Mark all notifications as read
    read_all = await client.post("/api/v1/notifications/read-all", headers=headers)
    assert read_all.status_code == 200


@pytest.mark.asyncio
async def test_alert_engine_health_status(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}

    health_res = await client.get("/api/v1/alerts/health", headers=headers)
    assert health_res.status_code == 200
    h_data = health_res.json()["data"]
    assert h_data["status"] == "HEALTHY"
    assert "IST" in h_data["server_time_ist"]
    assert "total_alerts" in h_data
    assert "active_alerts" in h_data
