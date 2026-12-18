"""Admin Management & Diagnostic Endpoints for Indian Market Data Infrastructure.
"""
from datetime import datetime
import logging
from typing import Any, Dict, List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.redis import cache_service
from app.db.session import get_db
from app.models.market_data import MarketCandle, MarketDataGap, MarketDataSyncHistory
from app.models.user import User
from app.schemas.market_data import (
    MarketDataGapResponse,
    ProviderHealthResponse,
    SyncHistoryResponse,
)
from app.services.auth_service import get_current_user
from app.services.market_data.calendar import IST
from app.services.market_data.factory import get_market_data_provider
from app.services.market_data.mapper import InstrumentMapper
from app.services.market_data.service import MarketDataService
from app.services.market_data.streaming import ws_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/market-data", tags=["Admin Market Data"])


async def get_current_admin_user(current_user: User = Depends(get_current_user)) -> User:
    """RBAC Dependency: restricts route access strictly to ADMIN role."""
    if current_user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user


class BackfillRequest(BaseModel):
    exchange: str = "NSE"
    symbol: str
    interval: str = "1d"
    from_date: datetime
    to_date: datetime


class SyncTriggerRequest(BaseModel):
    provider: Optional[str] = None
    exchange: str = "NSE"
    sync_type: str = "INSTRUMENT_MAP"  # INSTRUMENT_MAP, QUOTE_SNAPSHOT


@router.get("/providers")
async def list_providers(
    current_admin: User = Depends(get_current_admin_user),
) -> Dict[str, Any]:
    """List available providers and identify currently active configuration."""
    return {
        "active_provider": settings.MARKET_DATA_PROVIDER,
        "available_providers": [
            {
                "name": "KITE",
                "label": "Zerodha Kite Connect",
                "features": ["REST Quotes", "Streaming Ticks", "Historical OHLCV", "Indices"],
                "requires_api_key": True,
            },
            {
                "name": "SANDBOX",
                "label": "Deterministic Indian Market Sandbox",
                "features": ["Simulated Quotes", "Historical OHLCV", "Indices", "Offline Support"],
                "requires_api_key": False,
            },
            {
                "name": "UPSTOX",
                "label": "Upstox Market Data Adapter",
                "features": ["REST Quotes", "Historical OHLCV"],
                "requires_api_key": True,
            },
        ],
    }


@router.post("/provider/test", response_model=ProviderHealthResponse)
async def test_provider_connection(
    provider_name: Optional[str] = None,
    current_admin: User = Depends(get_current_admin_user),
) -> ProviderHealthResponse:
    """Validate provider credentials and connectivity."""
    provider = get_market_data_provider()
    res = await provider.test_connection()
    return ProviderHealthResponse(
        provider=res.get("provider", settings.MARKET_DATA_PROVIDER),
        status=res.get("status", "UNKNOWN"),
        connected=res.get("connected", False),
        message=res.get("message", ""),
        latency_ms=res.get("latency_ms"),
        details=res,
    )


@router.get("/sync-history", response_model=List[SyncHistoryResponse])
async def get_sync_history(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user),
) -> List[SyncHistoryResponse]:
    """Retrieve audit history of market data syncs, backfills, and mappings."""
    stmt = (
        select(MarketDataSyncHistory)
        .order_by(desc(MarketDataSyncHistory.started_at))
        .offset(offset)
        .limit(limit)
    )
    res = await db.execute(stmt)
    records = res.scalars().all()
    return [SyncHistoryResponse.model_validate(r) for r in records]


@router.get("/gaps", response_model=List[MarketDataGapResponse])
async def get_detected_gaps(
    resolution_status: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user),
) -> List[MarketDataGapResponse]:
    """List detected missing candle sequences across tracked instruments."""
    stmt = select(MarketDataGap).order_by(desc(MarketDataGap.detection_time)).limit(limit)
    if resolution_status:
        stmt = stmt.where(MarketDataGap.resolution_status == resolution_status.upper())

    res = await db.execute(stmt)
    records = res.scalars().all()
    return [MarketDataGapResponse.model_validate(r) for r in records]


@router.post("/sync")
async def trigger_sync(
    payload: SyncTriggerRequest,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user),
) -> Dict[str, Any]:
    """Trigger instrument token mapping or snapshot sync."""
    provider = get_market_data_provider()
    mapper = InstrumentMapper(db=db)

    if payload.sync_type == "INSTRUMENT_MAP":
        raw_instruments = await provider.fetch_instruments(payload.exchange)
        history = await mapper.sync_provider_instruments(
            provider=provider.provider_name,
            exchange=payload.exchange,
            raw_instruments=raw_instruments,
        )
        return {
            "status": "COMPLETED",
            "sync_id": str(history.id),
            "matched": history.successful_count,
            "unmatched": history.failed_count,
        }
    else:
        return {"status": "SKIPPED", "message": f"Sync type {payload.sync_type} initiated."}


@router.post("/backfill")
async def backfill_history(
    payload: BackfillRequest,
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user),
) -> Dict[str, Any]:
    """Trigger historical candle ingestion for a given symbol."""
    service = MarketDataService(db=db)
    result = await service.get_historical_candles(
        exchange=payload.exchange,
        symbol=payload.symbol,
        interval=payload.interval,
        from_date=payload.from_date,
        to_date=payload.to_date,
    )
    return {
        "status": "COMPLETED",
        "symbol": payload.symbol,
        "exchange": payload.exchange,
        "interval": payload.interval,
        "candles_saved": result.count,
        "data_status": result.data_status,
    }


@router.get("/health")
async def market_data_health(
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin_user),
) -> Dict[str, Any]:
    """Comprehensive health and diagnostic summary for market data infrastructure."""
    provider = get_market_data_provider()
    provider_test = await provider.test_connection()
    cache_health = await cache_service.get_health()
    ws_stats = ws_manager.get_stats()

    return {
        "timestamp": datetime.now(IST).isoformat(),
        "provider": {
            "active": settings.MARKET_DATA_PROVIDER,
            "health": provider_test,
        },
        "cache": cache_health,
        "streaming": ws_stats,
    }
