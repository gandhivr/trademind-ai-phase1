"""
Historical Market Data Ingestion & Data Quality Service for TradeMind AI Phase 5.1.
Expands coverage across NSE and BSE instruments with multi-year daily and intraday candles.
Detects missing candles, duplicates, suspicious price bounds, and corporate-action discontinuities.
Features resumable downloads, rate-limiting, and retry handling.
"""
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
import logging
from typing import Dict, List, Optional, Tuple, Any
import uuid

import numpy as np
import pandas as pd
from sqlalchemy import select, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.stock import Stock
from app.models.market_data import MarketCandle, MarketDataGap, MarketDataSyncHistory
from app.services.market_data.calendar import IST, to_ist
from app.services.market_data.providers.live_exchange_provider import LiveExchangeProvider

logger = logging.getLogger(__name__)

# Core universe for expanded Phase 5.1 historical coverage
EXPANDED_UNIVERSE: List[Tuple[str, str]] = [
    # Top NSE Largecaps
    ("NSE", "RELIANCE"),
    ("NSE", "TCS"),
    ("NSE", "HDFCBANK"),
    ("NSE", "INFY"),
    ("NSE", "ICICIBANK"),
    ("NSE", "TATAMOTORS"),
    ("NSE", "BHARTIARTL"),
    ("NSE", "SBIN"),
    ("NSE", "ITC"),
    ("NSE", "LT"),
    # Additional NSE Midcaps & Existing Universe
    ("NSE", "COCHINSHIP"),
    ("NSE", "HINDALCO"),
    ("NSE", "SAKAR"),
    ("NSE", "AXISBANK"),
    ("NSE", "KOTAKBANK"),
    # Top BSE Equities
    ("BSE", "RELIANCE"),
    ("BSE", "TCS"),
    ("BSE", "INFY"),
    ("BSE", "500253"),
    # Key Indian Benchmark Indices
    ("NSE", "NIFTY 50"),
    ("BSE", "SENSEX"),
]


class DataIngestionService:
    """
    Manages historical candle ingestion, anomaly detection, gap logging,
    and resumable synchronization.
    """

    def __init__(self, db: AsyncSession, provider: Optional[LiveExchangeProvider] = None) -> None:
        self.db = db
        self.provider = provider or LiveExchangeProvider()

    async def _resolve_or_create_stock(self, exchange: str, symbol: str) -> Stock:
        """Finds existing stock record or creates a master record if missing."""
        ex_upper = exchange.upper()
        sym_upper = symbol.upper()

        stmt = select(Stock).where(Stock.exchange == ex_upper, Stock.symbol == sym_upper)
        res = await self.db.execute(stmt)
        stock = res.scalar_one_or_none()

        if stock is None:
            # Create master record for index or missing equity
            is_index = sym_upper in ("NIFTY 50", "NIFTY BANK", "SENSEX", "INDIA VIX") or sym_upper.startswith("^")
            stock = Stock(
                id=uuid.uuid4(),
                symbol=sym_upper,
                name=f"{sym_upper} Benchmark Index" if is_index else sym_upper,
                exchange=ex_upper,
                isin=f"IN9{sym_upper[:9]}01",
                is_active=True,
            )
            self.db.add(stock)
            await self.db.flush()

        return stock

    async def sync_symbol_history(
        self,
        exchange: str,
        symbol: str,
        interval: str = "1d",
        years: int = 3,
    ) -> Dict[str, Any]:
        """
        Synchronizes multi-year historical candles for a single symbol.
        Resumable: queries provider and inserts new bars or updates existing bars.
        Detects price bounds, gaps, and corporate actions.
        """
        ex = exchange.upper()
        sym = symbol.upper()
        stock = await self._resolve_or_create_stock(ex, sym)

        now_ist = datetime.now(IST)
        from_date = now_ist - timedelta(days=years * 365)

        # 1. Fetch from provider with retry
        raw_candles = await self.provider.get_historical_candles(
            exchange=ex,
            symbol=sym,
            interval=interval,
            from_date=from_date,
            to_date=now_ist,
        )

        if not raw_candles:
            return {
                "symbol": sym,
                "exchange": ex,
                "inserted": 0,
                "updated": 0,
                "gaps": 0,
                "anomalies": 0,
                "total": 0,
                "status": "NO_DATA",
            }

        # 2. Sort chronologically
        raw_candles.sort(key=lambda x: x["candle_timestamp"])

        inserted_count = 0
        updated_count = 0
        anomalies_detected = 0
        gaps_detected = 0

        # Query existing candles for this stock & interval to batch check
        stmt_existing = select(MarketCandle.candle_timestamp).where(
            MarketCandle.stock_id == stock.id,
            MarketCandle.interval == interval,
        )
        res_existing = await self.db.execute(stmt_existing)
        existing_timestamps = set(res_existing.scalars().all())

        prev_candle: Optional[Dict[str, Any]] = None

        for c in raw_candles:
            ts = c["candle_timestamp"]
            o, h, l, cl = float(c["open"]), float(c["high"]), float(c["low"]), float(c["close"])
            vol = int(c.get("volume", 0))

            # Quality Check 1: Physical price bounds
            if o <= 0 or h <= 0 or l <= 0 or cl <= 0 or h < l or h < max(o, cl) or l > min(o, cl):
                anomalies_detected += 1
                continue

            # Quality Check 2: Corporate action / Split discontinuity check (> 40% jump)
            is_discontinuity = False
            if prev_candle is not None:
                prev_cl = float(prev_candle["close"])
                pct_change = abs(cl - prev_cl) / prev_cl if prev_cl > 0 else 0.0
                if pct_change > 0.40:
                    is_discontinuity = True
                    anomalies_detected += 1

                # Quality Check 3: Multi-day gap detection (> 4 days between bars during weekdays)
                delta_days = (ts.date() - prev_candle["candle_timestamp"].date()).days
                if delta_days > 4:
                    gaps_detected += 1
                    gap_rec = MarketDataGap(
                        id=uuid.uuid4(),
                        stock_id=stock.id,
                        provider=self.provider.provider_name,
                        interval=interval,
                        missing_from=prev_candle["candle_timestamp"],
                        missing_to=ts,
                        detection_time=now_ist,
                        resolution_status="DETECTED",
                        resolution_notes=f"Gap of {delta_days} days detected between candles.",
                    )
                    self.db.add(gap_rec)

            prev_candle = c

            if ts in existing_timestamps:
                # Update existing
                stmt_upd = select(MarketCandle).where(
                    MarketCandle.stock_id == stock.id,
                    MarketCandle.interval == interval,
                    MarketCandle.candle_timestamp == ts,
                )
                mc = (await self.db.execute(stmt_upd)).scalar_one_or_none()
                if mc:
                    mc.open = Decimal(str(round(o, 2)))
                    mc.high = Decimal(str(round(h, 2)))
                    mc.low = Decimal(str(round(l, 2)))
                    mc.close = Decimal(str(round(cl, 2)))
                    mc.volume = vol
                    mc.is_adjusted = not is_discontinuity
                    mc.data_status = "HISTORICAL"
                    updated_count += 1
            else:
                # Insert new candle
                mc = MarketCandle(
                    id=uuid.uuid4(),
                    stock_id=stock.id,
                    provider=self.provider.provider_name,
                    exchange=ex,
                    symbol=sym,
                    interval=interval,
                    candle_timestamp=ts,
                    open=Decimal(str(round(o, 2))),
                    high=Decimal(str(round(h, 2))),
                    low=Decimal(str(round(l, 2))),
                    close=Decimal(str(round(cl, 2))),
                    volume=vol,
                    is_adjusted=not is_discontinuity,
                    data_status="HISTORICAL",
                )
                self.db.add(mc)
                existing_timestamps.add(ts)
                inserted_count += 1

        try:
            await self.db.commit()
        except Exception as e:
            logger.error("Error committing candles for %s: %s", sym, e)
            await self.db.rollback()

        return {
            "symbol": sym,
            "exchange": ex,
            "inserted": inserted_count,
            "updated": updated_count,
            "gaps": gaps_detected,
            "anomalies": anomalies_detected,
            "total": inserted_count + updated_count,
            "status": "SUCCESS",
        }

    async def sync_universe(
        self,
        pairs: Optional[List[Tuple[str, str]]] = None,
        interval: str = "1d",
        years: int = 3,
    ) -> Dict[str, Any]:
        """
        Syncs entire universe with rate limiting and audit trail in market_data_sync_history.
        """
        targets = pairs or EXPANDED_UNIVERSE
        sync_id = uuid.uuid4()
        started_at = datetime.now(IST)

        # Create audit entry
        sync_rec = MarketDataSyncHistory(
            id=sync_id,
            provider=self.provider.provider_name,
            exchange="MULTI",
            sync_type=f"HISTORICAL_{interval.upper()}_{years}Y",
            instrument_count=len(targets),
            successful_count=0,
            failed_count=0,
            started_at=started_at,
            status="IN_PROGRESS",
        )
        self.db.add(sync_rec)
        await self.db.commit()

        total_inserted = 0
        total_updated = 0
        total_gaps = 0
        total_anomalies = 0
        successful_symbols = []
        failed_symbols = []

        for ex, sym in targets:
            try:
                res = await self.sync_symbol_history(ex, sym, interval=interval, years=years)
                if res["status"] == "SUCCESS":
                    successful_symbols.append(f"{ex}:{sym}")
                    total_inserted += res["inserted"]
                    total_updated += res["updated"]
                    total_gaps += res["gaps"]
                    total_anomalies += res["anomalies"]
                else:
                    failed_symbols.append(f"{ex}:{sym}")
            except Exception as e:
                logger.warning("Failed sync for %s:%s: %s", ex, sym, e)
                failed_symbols.append(f"{ex}:{sym}")

            # Rate limit politeness: 0.25s between requests
            await asyncio.sleep(0.25)

        # Update audit entry
        completed_at = datetime.now(IST)
        sync_rec.successful_count = len(successful_symbols)
        sync_rec.failed_count = len(failed_symbols)
        sync_rec.completed_at = completed_at
        sync_rec.status = "COMPLETED" if not failed_symbols else "PARTIAL"
        sync_rec.error_summary = f"Failed: {', '.join(failed_symbols)}" if failed_symbols else None

        try:
            await self.db.commit()
        except Exception:
            await self.db.rollback()

        return {
            "sync_id": str(sync_id),
            "status": sync_rec.status,
            "instrument_count": len(targets),
            "successful_count": len(successful_symbols),
            "failed_count": len(failed_symbols),
            "total_inserted": total_inserted,
            "total_updated": total_updated,
            "total_gaps_logged": total_gaps,
            "total_anomalies_flagged": total_anomalies,
            "duration_seconds": round((completed_at - started_at).total_seconds(), 2),
            "successful_symbols": successful_symbols,
        }
