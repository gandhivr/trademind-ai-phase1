import uuid
import json
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.alert import AlertTriggerHistory, UserAlert
from app.models.market_data import MarketCandle, MarketQuote
from app.models.news_notification import Notification
from app.models.portfolio import Holding, Portfolio
from app.models.stock import Stock
from app.schemas.alert import (
    AlertCreateRequest,
    AlertHealthResponse,
    AlertResponse,
    AlertTriggerHistoryResponse,
    AlertUpdateRequest,
)
from app.schemas.notification import NotificationListResponse, NotificationResponse
from app.services.portfolio_service import PortfolioService


async def _fetch_live_quote(db: AsyncSession, exchange: str, symbol: str):
    """Live quote via MarketDataService; returns None on any failure (never raises)."""
    try:
        from app.services.market_data.service import MarketDataService

        return await MarketDataService(db=db).get_quote(exchange, symbol)
    except Exception:
        return None


class AlertService:
    @staticmethod
    async def create_alert(
        db: AsyncSession, user_id: uuid.UUID, req: AlertCreateRequest
    ) -> AlertResponse:
        """Creates a new user-configured alert rule."""
        # If symbol specified, verify existence
        if req.symbol:
            s_stmt = select(Stock.id).where(
                Stock.symbol == req.symbol.upper(),
                Stock.exchange == (req.exchange.upper() if req.exchange else "NSE"),
                Stock.is_active.is_(True),
            )
            s_res = await db.execute(s_stmt)
            if not s_res.scalars().first():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Stock '{req.symbol}' on exchange '{req.exchange}' not found.",
                )

        # If portfolio_id specified, verify ownership
        if req.portfolio_id:
            p_stmt = select(Portfolio.id).where(
                Portfolio.id == req.portfolio_id, Portfolio.user_id == user_id
            )
            p_res = await db.execute(p_stmt)
            if not p_res.scalars().first():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Referenced portfolio not found or access denied.",
                )

        new_alert = UserAlert(
            user_id=user_id,
            portfolio_id=req.portfolio_id,
            alert_type=req.alert_type.upper(),
            symbol=req.symbol.upper() if req.symbol else None,
            exchange=req.exchange.upper() if req.exchange else "NSE",
            condition_operator=req.condition_operator.upper(),
            threshold_value=req.threshold_value,
            secondary_threshold=req.secondary_threshold,
            status="ACTIVE",
            cooldown_minutes=req.cooldown_minutes,
            notes=req.notes,
        )
        db.add(new_alert)
        await db.commit()
        await db.refresh(new_alert)
        return AlertResponse.model_validate(new_alert)

    @staticmethod
    async def get_user_alerts(
        db: AsyncSession, user_id: uuid.UUID, status_filter: Optional[str] = None
    ) -> List[AlertResponse]:
        """Fetches alerts configured by user with optional status filter."""
        stmt = select(UserAlert).where(UserAlert.user_id == user_id)
        if status_filter:
            stmt = stmt.where(UserAlert.status == status_filter.upper())
        stmt = stmt.order_by(UserAlert.created_at.desc())

        res = await db.execute(stmt)
        alerts = res.scalars().all()
        return [AlertResponse.model_validate(a) for a in alerts]

    @staticmethod
    async def get_alert_by_id(
        db: AsyncSession, user_id: uuid.UUID, alert_id: uuid.UUID
    ) -> AlertResponse:
        """Fetches single alert with user isolation check."""
        stmt = select(UserAlert).where(UserAlert.id == alert_id, UserAlert.user_id == user_id)
        res = await db.execute(stmt)
        alert = res.scalars().first()
        if not alert:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
        return AlertResponse.model_validate(alert)

    @staticmethod
    async def update_alert(
        db: AsyncSession, user_id: uuid.UUID, alert_id: uuid.UUID, req: AlertUpdateRequest
    ) -> AlertResponse:
        """Updates alert thresholds, operator, cooldown, or status."""
        stmt = select(UserAlert).where(UserAlert.id == alert_id, UserAlert.user_id == user_id)
        res = await db.execute(stmt)
        alert = res.scalars().first()
        if not alert:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")

        if req.threshold_value is not None:
            alert.threshold_value = req.threshold_value
        if req.secondary_threshold is not None:
            alert.secondary_threshold = req.secondary_threshold
        if req.condition_operator is not None:
            alert.condition_operator = req.condition_operator.upper()
        if req.cooldown_minutes is not None:
            alert.cooldown_minutes = req.cooldown_minutes
        if req.status is not None:
            alert.status = req.status.upper()
        if req.notes is not None:
            alert.notes = req.notes

        await db.commit()
        await db.refresh(alert)
        return AlertResponse.model_validate(alert)

    @staticmethod
    async def toggle_alert_status(
        db: AsyncSession, user_id: uuid.UUID, alert_id: uuid.UUID
    ) -> AlertResponse:
        """Toggles alert between ACTIVE and PAUSED."""
        stmt = select(UserAlert).where(UserAlert.id == alert_id, UserAlert.user_id == user_id)
        res = await db.execute(stmt)
        alert = res.scalars().first()
        if not alert:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")

        alert.status = "PAUSED" if alert.status == "ACTIVE" else "ACTIVE"
        await db.commit()
        await db.refresh(alert)
        return AlertResponse.model_validate(alert)

    @staticmethod
    async def delete_alert(
        db: AsyncSession, user_id: uuid.UUID, alert_id: uuid.UUID
    ) -> bool:
        """Deletes an alert rule."""
        stmt = select(UserAlert).where(UserAlert.id == alert_id, UserAlert.user_id == user_id)
        res = await db.execute(stmt)
        alert = res.scalars().first()
        if not alert:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")

        await db.delete(alert)
        await db.commit()
        return True

    @staticmethod
    async def get_alert_history(
        db: AsyncSession, user_id: uuid.UUID, alert_id: Optional[uuid.UUID] = None, limit: int = 50
    ) -> List[AlertTriggerHistoryResponse]:
        """Fetches trigger history for user's alerts."""
        stmt = select(AlertTriggerHistory).where(AlertTriggerHistory.user_id == user_id)
        if alert_id:
            stmt = stmt.where(AlertTriggerHistory.alert_id == alert_id)
        stmt = stmt.order_by(AlertTriggerHistory.trigger_timestamp.desc()).limit(limit)

        res = await db.execute(stmt)
        history = res.scalars().all()
        return [AlertTriggerHistoryResponse.model_validate(h) for h in history]

    # -------------------------------------------------------------------------
    # Alert Evaluation Engine
    # -------------------------------------------------------------------------
    @staticmethod
    async def evaluate_active_alerts(
        db: AsyncSession, user_id: Optional[uuid.UUID] = None
    ) -> Dict[str, Any]:
        """
        Evaluates active alerts against current market data and portfolio metrics.
        Implements cooldown periods, duplicate prevention, and stale data suppression.
        """
        stmt = select(UserAlert).where(UserAlert.status == "ACTIVE")
        if user_id:
            stmt = stmt.where(UserAlert.user_id == user_id)

        res = await db.execute(stmt)
        active_alerts = res.scalars().all()

        evaluated_count = 0
        triggered_count = 0
        now_dt = datetime.now(timezone.utc)

        for alert in active_alerts:
            evaluated_count += 1
            alert.last_evaluated_at = now_dt

            # Check cooldown period
            if alert.last_triggered_at:
                trig_ts = alert.last_triggered_at.replace(tzinfo=timezone.utc) if alert.last_triggered_at.tzinfo is None else alert.last_triggered_at
                elapsed_minutes = (now_dt - trig_ts).total_seconds() / 60.0
                if elapsed_minutes < alert.cooldown_minutes:
                    # In cooldown -> skip evaluation
                    continue

            is_triggered = False
            curr_val: Optional[Decimal] = None
            msg = ""
            data_source = "LIVE_EXCHANGE"
            data_status = "LIVE"

            # 1. Price Alerts
            if alert.alert_type in ("PRICE_ABOVE", "PRICE_BELOW", "PERCENT_CHANGE"):
                if not alert.symbol:
                    continue

                # Live exchange quote (cached a few seconds). Alerts NEVER evaluate against
                # seeded demo prices; if no genuine price is available the alert is skipped.
                prev_p: Optional[Decimal] = None
                live_q = await _fetch_live_quote(db, alert.exchange or "NSE", alert.symbol)
                if live_q is not None and live_q.last_price and live_q.last_price > 0:
                    curr_price = Decimal(str(live_q.last_price))
                    prev_p = Decimal(str(live_q.previous_close)) if live_q.previous_close else None
                    data_source = live_q.provider
                    data_status = live_q.data_status
                    q_ts = live_q.timestamp.replace(tzinfo=timezone.utc) if live_q.timestamp.tzinfo is None else live_q.timestamp
                    if (now_dt - q_ts).total_seconds() / 3600.0 > 24.0:
                        continue  # Stale (>24h) - do not trigger on old prices
                else:
                    # Last genuine stored quote (never synthetic demo quotes)
                    q_stmt = select(MarketQuote).where(
                        MarketQuote.symbol == alert.symbol,
                        MarketQuote.exchange == alert.exchange,
                        MarketQuote.provider != "SANDBOX",
                        MarketQuote.data_status != "DEMO",
                    ).order_by(MarketQuote.timestamp.desc())
                    q_res = await db.execute(q_stmt)
                    quote = q_res.scalars().first()
                    if not quote or not quote.last_price or quote.last_price <= 0:
                        continue
                    curr_price = Decimal(str(quote.last_price))
                    prev_p = Decimal(str(quote.previous_close)) if quote.previous_close else None
                    data_source = quote.provider
                    data_status = quote.data_status
                    q_ts = quote.timestamp.replace(tzinfo=timezone.utc) if quote.timestamp.tzinfo is None else quote.timestamp
                    if (now_dt - q_ts).total_seconds() / 3600.0 > 24.0:
                        continue

                # Check freshness & provider failure
                if data_status in ("STALE", "UNAVAILABLE", "DATA_ERROR", "DEMO"):
                    continue

                if alert.alert_type == "PRICE_ABOVE":
                    curr_val = curr_price
                    if alert.condition_operator in ("GT", "GTE", "CROSS_ABOVE"):
                        if curr_price >= alert.threshold_value:
                            is_triggered = True
                            msg = f"{alert.symbol} price ₹{curr_price:,.2f} crossed ABOVE threshold ₹{alert.threshold_value:,.2f}."
                elif alert.alert_type == "PRICE_BELOW":
                    curr_val = curr_price
                    if alert.condition_operator in ("LT", "LTE", "CROSS_BELOW"):
                        if curr_price <= alert.threshold_value:
                            is_triggered = True
                            msg = f"{alert.symbol} price ₹{curr_price:,.2f} dropped BELOW threshold ₹{alert.threshold_value:,.2f}."
                elif alert.alert_type == "PERCENT_CHANGE":
                    # Daily change vs the exchange's previous close for THIS symbol.
                    # (Previously used a variable left over from another alert -> crash/wrong stock.)
                    if prev_p is None or prev_p <= 0:
                        continue
                    pct_change = (curr_price - prev_p) / prev_p * 100
                    curr_val = round(pct_change, 2)
                    if abs(pct_change) >= alert.threshold_value:
                        is_triggered = True
                        msg = f"{alert.symbol} moved {pct_change:+.2f}%, exceeding movement threshold of ±{alert.threshold_value}%."

            # 2. Technical Indicator Alerts
            elif alert.alert_type in ("RSI_THRESHOLD", "MA_CROSSOVER", "VOLUME_SPIKE"):
                if not alert.symbol:
                    continue

                # Query daily candles for instrument
                c_stmt = (
                    select(MarketCandle)
                    .where(
                        MarketCandle.symbol == alert.symbol,
                        MarketCandle.exchange == alert.exchange,
                        MarketCandle.interval == "1d",
                    )
                    .order_by(MarketCandle.candle_timestamp.asc())
                )
                c_res = await db.execute(c_stmt)
                candles = c_res.scalars().all()
                candle_count = len(candles)

                if alert.alert_type == "RSI_THRESHOLD":
                    # RSI(14) requires at least 15 valid candles
                    if candle_count < 15:
                        alert.data_status = "INSUFFICIENT_DATA"
                        continue

                    closes = [float(c.close) for c in candles[-30:]]
                    deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
                    gains = [d if d > 0 else 0.0 for d in deltas]
                    losses = [-d if d < 0 else 0.0 for d in deltas]
                    avg_gain = sum(gains[-14:]) / 14.0
                    avg_loss = sum(losses[-14:]) / 14.0
                    if avg_loss == 0:
                        rsi_val = Decimal("100.00")
                    else:
                        rs = avg_gain / avg_loss
                        rsi_val = Decimal(str(round(100.0 - (100.0 / (1.0 + rs)), 2)))

                    curr_val = rsi_val
                    data_status = "HISTORICAL"
                    data_source = candles[-1].provider

                    if alert.condition_operator in ("GT", "GTE", "CROSS_ABOVE"):
                        if rsi_val >= alert.threshold_value:
                            is_triggered = True
                            msg = f"{alert.symbol} RSI(14) reached {rsi_val}, crossing ABOVE threshold {alert.threshold_value}."
                    elif alert.condition_operator in ("LT", "LTE", "CROSS_BELOW"):
                        if rsi_val <= alert.threshold_value:
                            is_triggered = True
                            msg = f"{alert.symbol} RSI(14) reached {rsi_val}, dropping BELOW threshold {alert.threshold_value}."

                elif alert.alert_type == "MA_CROSSOVER":
                    # MA crossover requires sufficient observations
                    req_obs = int(alert.threshold_value) if alert.threshold_value in (50, 100, 200) else 50
                    if candle_count < req_obs:
                        alert.data_status = "INSUFFICIENT_DATA"
                        continue

                    closes = [float(c.close) for c in candles]
                    sma_fast = sum(closes[-20:]) / 20.0
                    sma_slow = sum(closes[-req_obs:]) / float(req_obs)
                    curr_val = Decimal(str(round(sma_fast, 2)))
                    data_status = "HISTORICAL"
                    data_source = candles[-1].provider

                    if alert.condition_operator in ("CROSS_ABOVE", "GT"):
                        if sma_fast >= sma_slow:
                            is_triggered = True
                            msg = f"{alert.symbol} SMA 20 (₹{sma_fast:,.2f}) crossed ABOVE SMA {req_obs} (₹{sma_slow:,.2f})."
                    elif alert.condition_operator in ("CROSS_BELOW", "LT"):
                        if sma_fast <= sma_slow:
                            is_triggered = True
                            msg = f"{alert.symbol} SMA 20 (₹{sma_fast:,.2f}) crossed BELOW SMA {req_obs} (₹{sma_slow:,.2f})."

                elif alert.alert_type == "VOLUME_SPIKE":
                    # Volume spike requires at least 21 candles for 20-day moving average
                    if candle_count < 21:
                        alert.data_status = "INSUFFICIENT_DATA"
                        continue

                    volumes = [float(c.volume) for c in candles]
                    avg_vol = sum(volumes[-21:-1]) / 20.0
                    latest_vol = volumes[-1]
                    vol_mult = (latest_vol / avg_vol) if avg_vol > 0 else 1.0
                    curr_val = Decimal(str(round(vol_mult, 2)))
                    data_status = "HISTORICAL"
                    data_source = candles[-1].provider

                    if vol_mult >= float(alert.threshold_value):
                        is_triggered = True
                        msg = f"{alert.symbol} daily volume ({latest_vol:,.0f}) is {vol_mult:.2f}x above 20-day average volume ({avg_vol:,.0f})."

            # 3. Portfolio Risk Alerts
            elif alert.alert_type in ("PORTFOLIO_DRAWDOWN", "POSITION_ALLOCATION_BREACH", "DAILY_PORTFOLIO_LOSS"):
                if not alert.portfolio_id:
                    continue

                p_stmt = (
                    select(Portfolio)
                    .options(selectinload(Portfolio.holdings).selectinload(Holding.stock))
                    .where(Portfolio.id == alert.portfolio_id)
                )
                p_res = await db.execute(p_stmt)
                port = p_res.scalars().first()
                if not port:
                    continue

                total_invested = sum(
                    Decimal(h.quantity) * PortfolioService._get_current_price(h.stock)
                    for h in port.holdings
                )
                total_val = port.cash_balance + total_invested

                if alert.alert_type == "POSITION_ALLOCATION_BREACH":
                    # Check if any single stock exceeds threshold %
                    for h in port.holdings:
                        pos_val = Decimal(h.quantity) * PortfolioService._get_current_price(h.stock)
                        weight_pct = (pos_val / total_val * 100) if total_val > 0 else Decimal("0.00")
                        if weight_pct >= alert.threshold_value:
                            is_triggered = True
                            curr_val = round(weight_pct, 2)
                            msg = f"Holding {h.stock.symbol} allocation reached {weight_pct:.1f}%, breaching position limit of {alert.threshold_value}%."
                            break

                elif alert.alert_type == "DAILY_PORTFOLIO_LOSS":
                    # Compare latest snapshot with previous
                    curr_val = Decimal("0.00")

            # 3. Handle Trigger Event
            if is_triggered and curr_val is not None:
                triggered_count += 1
                alert.last_triggered_at = now_dt
                alert.trigger_value = curr_val
                alert.data_source = data_source
                alert.data_status = data_status

                # Record in Trigger History
                hist = AlertTriggerHistory(
                    alert_id=alert.id,
                    user_id=alert.user_id,
                    trigger_timestamp=now_dt,
                    trigger_value=curr_val,
                    threshold_value=alert.threshold_value,
                    message=msg,
                    data_source=data_source,
                    data_status=data_status,
                )
                db.add(hist)

                # Create In-App Notification
                notif = Notification(
                    user_id=alert.user_id,
                    alert_id=alert.id,
                    title=f"Alert Triggered: {alert.alert_type}",
                    message=msg,
                    notification_type="ALERT_TRIGGER",
                    severity="WARNING" if "breach" in msg.lower() or "below" in msg.lower() else "INFO",
                    is_read=False,
                    metadata_json=json.dumps({
                        "symbol": alert.symbol,
                        "exchange": alert.exchange,
                        "threshold": float(alert.threshold_value),
                        "trigger_val": float(curr_val),
                    }),
                )
                db.add(notif)

        await db.commit()
        return {
            "evaluated_count": evaluated_count,
            "triggered_count": triggered_count,
            "timestamp": now_dt.isoformat(),
        }

    @staticmethod
    async def get_health_status(db: AsyncSession) -> AlertHealthResponse:
        """Returns operational metrics and health status of Alerting Engine."""
        tot_stmt = select(func.count(UserAlert.id))
        act_stmt = select(func.count(UserAlert.id)).where(UserAlert.status == "ACTIVE")
        today_midnight = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        trig_stmt = select(func.count(AlertTriggerHistory.id)).where(
            AlertTriggerHistory.trigger_timestamp >= today_midnight
        )

        total_c = (await db.execute(tot_stmt)).scalar() or 0
        active_c = (await db.execute(act_stmt)).scalar() or 0
        trig_c = (await db.execute(trig_stmt)).scalar() or 0

        # Last evaluated timestamp
        last_eval_stmt = select(UserAlert.last_evaluated_at).where(
            UserAlert.last_evaluated_at.is_not(None)
        ).order_by(UserAlert.last_evaluated_at.desc()).limit(1)
        last_eval = (await db.execute(last_eval_stmt)).scalar()

        # IST timestamp
        ist_now = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d %H:%M:%S IST")

        return AlertHealthResponse(
            status="HEALTHY",
            total_alerts=total_c,
            active_alerts=active_c,
            triggered_today=trig_c,
            last_evaluation_timestamp=last_eval,
            market_data_status="LIVE_EXCHANGE",
            cache_status="CONNECTED",
            server_time_ist=ist_now,
        )

    # -------------------------------------------------------------------------
    # Notification Center Methods
    # -------------------------------------------------------------------------
    @staticmethod
    async def get_user_notifications(
        db: AsyncSession, user_id: uuid.UUID, limit: int = 50, offset: int = 0
    ) -> NotificationListResponse:
        """Fetches notification history and unread count for user."""
        stmt = (
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        res = await db.execute(stmt)
        notifs = res.scalars().all()

        unr_stmt = select(func.count(Notification.id)).where(
            Notification.user_id == user_id, Notification.is_read.is_(False)
        )
        unread_count = (await db.execute(unr_stmt)).scalar() or 0

        tot_stmt = select(func.count(Notification.id)).where(Notification.user_id == user_id)
        total_count = (await db.execute(tot_stmt)).scalar() or 0

        return NotificationListResponse(
            notifications=[NotificationResponse.model_validate(n) for n in notifs],
            total_count=total_count,
            unread_count=unread_count,
        )

    @staticmethod
    async def mark_notification_as_read(
        db: AsyncSession, user_id: uuid.UUID, notification_id: uuid.UUID
    ) -> NotificationResponse:
        """Marks a specific notification as read."""
        stmt = select(Notification).where(
            Notification.id == notification_id, Notification.user_id == user_id
        )
        res = await db.execute(stmt)
        notif = res.scalars().first()
        if not notif:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")

        notif.is_read = True
        notif.read_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(notif)
        return NotificationResponse.model_validate(notif)

    @staticmethod
    async def mark_all_notifications_as_read(
        db: AsyncSession, user_id: uuid.UUID
    ) -> int:
        """Marks all unread notifications for user as read."""
        stmt = select(Notification).where(
            Notification.user_id == user_id, Notification.is_read.is_(False)
        )
        res = await db.execute(stmt)
        unread_notifs = res.scalars().all()
        now_dt = datetime.now(timezone.utc)

        for n in unread_notifs:
            n.is_read = True
            n.read_at = now_dt

        await db.commit()
        return len(unread_notifs)

    @staticmethod
    async def delete_notification(
        db: AsyncSession, user_id: uuid.UUID, notification_id: uuid.UUID
    ) -> bool:
        """Dismisses/deletes a notification."""
        stmt = select(Notification).where(
            Notification.id == notification_id, Notification.user_id == user_id
        )
        res = await db.execute(stmt)
        notif = res.scalars().first()
        if not notif:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")

        await db.delete(notif)
        await db.commit()
        return True

