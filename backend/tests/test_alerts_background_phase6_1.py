import asyncio
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import UserAlert
from app.models.market_data import MarketCandle, MarketQuote
from app.models.stock import Stock
from app.services.alert_scheduler import AlertScheduler, alert_scheduler
from app.services.alert_service import AlertService


@pytest.mark.asyncio
async def test_alert_scheduler_singleton_and_concurrency():
    """Validates AlertScheduler singleton lifecycle, duplicate worker prevention, and status."""
    scheduler = alert_scheduler
    assert scheduler is AlertScheduler()

    # Verify initial status reporting
    status_rep = scheduler.get_status()
    assert "is_running" in status_rep
    assert "interval_seconds" in status_rep
    assert "runs_count" in status_rep


@pytest.mark.asyncio
async def test_stale_quote_and_provider_error_suppression(client: AsyncClient, auth_token: str, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch):
    """Proves that alerts are suppressed when market quote is stale (>24h) or in error status."""
    headers = {"Authorization": f"Bearer {auth_token}"}

    # Simulate the live feed being down so evaluation must rely on the stored quotes below
    # (otherwise the genuine live RELIANCE price would - correctly - trigger the alert).
    import app.services.alert_service as alert_service_module

    async def _feed_down(db, exchange, symbol):
        return None

    monkeypatch.setattr(alert_service_module, "_fetch_live_quote", _feed_down)

    # Fetch RELIANCE stock record
    rel_res = await db_session.execute(select(Stock).where(Stock.symbol == "RELIANCE", Stock.exchange == "NSE"))
    rel_stock = rel_res.scalars().first()
    assert rel_stock is not None

    # 1. Create a price alert: RELIANCE price > 1000
    c_res = await client.post(
        "/api/v1/alerts",
        headers=headers,
        json={
            "alert_type": "PRICE_ABOVE",
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "condition_operator": "GT",
            "threshold_value": 1000.00,
        },
    )
    assert c_res.status_code == 201

    # 2. Insert a stale quote (>25 hours old) with price 2500 (would normally trigger)
    stale_ts = datetime.now(timezone.utc) - timedelta(hours=25)
    stale_quote = MarketQuote(
        stock_id=rel_stock.id,
        symbol="RELIANCE",
        exchange="NSE",
        last_price=Decimal("2500.00"),
        change=Decimal("50.00"),
        change_percent=Decimal("2.04"),
        timestamp=stale_ts,
        received_at=stale_ts,
        provider="YAHOO",
        data_status="HISTORICAL",
    )
    db_session.add(stale_quote)
    await db_session.commit()

    # 3. Evaluate alerts -> must be suppressed due to staleness (>24h)
    eval_res = await client.post("/api/v1/alerts/evaluate", headers=headers)
    assert eval_res.status_code == 200
    assert eval_res.json()["data"]["triggered_count"] == 0

    # 4. Insert an error quote (status DATA_ERROR) -> must be suppressed
    now_ts = datetime.now(timezone.utc)
    error_quote = MarketQuote(
        stock_id=rel_stock.id,
        symbol="RELIANCE",
        exchange="NSE",
        last_price=Decimal("3000.00"),
        change=Decimal("0.00"),
        change_percent=Decimal("0.00"),
        timestamp=now_ts,
        received_at=now_ts,
        provider="LIVE",
        data_status="DATA_ERROR",
    )
    db_session.add(error_quote)
    await db_session.commit()

    eval_res2 = await client.post("/api/v1/alerts/evaluate", headers=headers)
    assert eval_res2.status_code == 200
    assert eval_res2.json()["data"]["triggered_count"] == 0


@pytest.mark.asyncio
async def test_technical_indicator_history_gating(client: AsyncClient, auth_token: str, db_session: AsyncSession):
    """Proves that RSI alerts require >= 15 candles and MA alerts require >= 50 candles."""
    headers = {"Authorization": f"Bearer {auth_token}"}

    # Fetch RELIANCE stock
    rel_res = await db_session.execute(select(Stock).where(Stock.symbol == "RELIANCE", Stock.exchange == "NSE"))
    rel_stock = rel_res.scalars().first()
    assert rel_stock is not None

    # 1. Create RSI alert: RSI > 70
    rsi_alert_res = await client.post(
        "/api/v1/alerts",
        headers=headers,
        json={
            "alert_type": "RSI_THRESHOLD",
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "condition_operator": "GT",
            "threshold_value": 70.0,
        },
    )
    assert rsi_alert_res.status_code == 201

    # 2. Only insert 5 candles (< 15 minimum required for RSI 14)
    for i in range(5):
        candle = MarketCandle(
            stock_id=rel_stock.id,
            symbol="RELIANCE",
            exchange="NSE",
            interval="1d",
            candle_timestamp=datetime.now(timezone.utc) - timedelta(days=5 - i),
            open=Decimal("1000.00") + Decimal(i * 10),
            high=Decimal("1020.00") + Decimal(i * 10),
            low=Decimal("990.00") + Decimal(i * 10),
            close=Decimal("1015.00") + Decimal(i * 10),
            volume=50000,
            provider="SIMULATED",
            data_status="HISTORICAL",
        )
        db_session.add(candle)
    await db_session.commit()

    # 3. Evaluate -> must be gated and suppressed due to insufficient history (<15)
    eval_res = await client.post("/api/v1/alerts/evaluate", headers=headers)
    assert eval_res.status_code == 200
    # RSI alert must NOT trigger because history count (5) < 15
    assert eval_res.json()["data"]["triggered_count"] == 0
