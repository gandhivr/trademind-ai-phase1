"""Instrument Mapping Engine.

Resolves external provider tokens/symbols to TradeMind AI internal Stock records
using multi-tier matching (exchange+symbol, ISIN cross-matching, BSE scrip code),
and persists mappings to the provider_instruments table.
"""
from datetime import datetime
import logging
from typing import Any, Dict, List, Optional
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.market_data import MarketDataSyncHistory, ProviderInstrument
from app.models.stock import Stock
from app.services.market_data.calendar import IST

logger = logging.getLogger(__name__)


class InstrumentMapper:
    """Manages mapping between broker instruments and internal securities."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def resolve_stock(self, exchange: str, symbol: str) -> Optional[Stock]:
        """Find an internal Stock by exchange and symbol."""
        stmt = select(Stock).where(
            Stock.exchange == exchange.upper(),
            Stock.symbol == symbol.upper(),
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def get_or_create_provider_instrument(
        self,
        stock: Stock,
        provider: str,
        provider_instrument_id: str,
        provider_symbol: str,
        segment: Optional[str] = None,
    ) -> ProviderInstrument:
        """Fetch existing ProviderInstrument or create a new mapping."""
        stmt = select(ProviderInstrument).where(
            ProviderInstrument.provider == provider.upper(),
            ProviderInstrument.exchange == stock.exchange.upper(),
            ProviderInstrument.provider_instrument_id == provider_instrument_id,
        )
        res = await self.db.execute(stmt)
        pi = res.scalar_one_or_none()

        now_ist = datetime.now(IST)
        if pi:
            pi.provider_symbol = provider_symbol
            pi.segment = segment or stock.exchange
            pi.last_verified_at = now_ist
            pi.active_status = "ACTIVE"
            return pi

        pi = ProviderInstrument(
            id=uuid.uuid4(),
            stock_id=stock.id,
            provider=provider.upper(),
            exchange=stock.exchange.upper(),
            provider_instrument_id=provider_instrument_id,
            provider_symbol=provider_symbol,
            segment=segment or stock.exchange,
            active_status="ACTIVE",
            last_verified_at=now_ist,
        )
        self.db.add(pi)
        return pi

    async def sync_provider_instruments(
        self,
        provider: str,
        exchange: str,
        raw_instruments: List[Dict[str, Any]],
    ) -> MarketDataSyncHistory:
        """Map a batch of raw instruments from a provider to internal stocks and audit log the result."""
        started_at = datetime.now(IST)
        sync_history = MarketDataSyncHistory(
            id=uuid.uuid4(),
            provider=provider.upper(),
            exchange=exchange.upper(),
            sync_type="INSTRUMENT_MAP",
            instrument_count=len(raw_instruments),
            successful_count=0,
            failed_count=0,
            started_at=started_at,
            status="IN_PROGRESS",
        )
        self.db.add(sync_history)
        await self.db.flush()

        matched = 0
        unmatched = 0

        # Pre-load existing stocks for exchange to avoid N+1 queries
        stocks_stmt = select(Stock).where(Stock.exchange == exchange.upper())
        stocks_res = await self.db.execute(stocks_stmt)
        all_stocks = stocks_res.scalars().all()

        symbol_map = {s.symbol.upper(): s for s in all_stocks}
        isin_map = {s.isin: s for s in all_stocks if s.isin}
        bse_map = {s.bse_scrip_code: s for s in all_stocks if s.bse_scrip_code}

        for item in raw_instruments:
            sym = str(item.get("provider_symbol", "")).upper()
            inst_id = str(item.get("provider_instrument_id", ""))
            isin = item.get("isin")
            scrip = item.get("bse_scrip_code")

            target_stock: Optional[Stock] = None

            # Tier 1: exact symbol match
            if sym in symbol_map:
                target_stock = symbol_map[sym]
            # Tier 2: ISIN match
            elif isin and isin in isin_map:
                target_stock = isin_map[isin]
            # Tier 3: BSE scrip match
            elif scrip and scrip in bse_map:
                target_stock = bse_map[scrip]

            if target_stock:
                await self.get_or_create_provider_instrument(
                    stock=target_stock,
                    provider=provider,
                    provider_instrument_id=inst_id,
                    provider_symbol=sym,
                    segment=item.get("segment"),
                )
                matched += 1
            else:
                unmatched += 1

        sync_history.successful_count = matched
        sync_history.failed_count = unmatched
        sync_history.completed_at = datetime.now(IST)
        sync_history.status = "COMPLETED"

        await self.db.commit()
        return sync_history
