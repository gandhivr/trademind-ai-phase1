"""Market Data API Endpoints (Quotes, History, Indices, Market Status, WebSocket).
"""
import asyncio
from datetime import datetime
import json
import logging
import time
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.services.market_data.live_price_agent import key_str, live_price_agent, parse_keys
from app.schemas.market_data import (
    BatchQuotesRequest,
    BatchQuotesResponse,
    HistoricalCandlesResponse,
    IndexQuoteResponse,
    MarketStatusResponse,
    QuoteResponse,
)
from app.services.market_data.service import MarketDataService
from app.services.market_data.streaming import ws_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/market", tags=["Market Data"])


@router.get("/status", response_model=MarketStatusResponse)
async def get_market_status(
    db: AsyncSession = Depends(get_db),
) -> MarketStatusResponse:
    """Retrieve current Indian stock market operational status and timings (Asia/Kolkata)."""
    service = MarketDataService(db=db)
    return await service.get_market_status()


@router.get("/indices", response_model=List[IndexQuoteResponse])
async def get_indices(
    db: AsyncSession = Depends(get_db),
) -> List[IndexQuoteResponse]:
    """Retrieve quotes for major Indian benchmark indices (NIFTY 50, NIFTY BANK, SENSEX, INDIA VIX)."""
    service = MarketDataService(db=db)
    return await service.get_indices()


@router.get("/quote/{exchange}/{symbol}", response_model=QuoteResponse)
async def get_quote(
    exchange: str,
    symbol: str,
    db: AsyncSession = Depends(get_db),
) -> QuoteResponse:
    """Retrieve real-time or delayed stock quote with explicit data status."""
    service = MarketDataService(db=db)
    quote = await service.get_quote(exchange, symbol)
    if not quote:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Quote not available for {exchange.upper()}:{symbol.upper()}",
        )
    return quote


@router.post("/quotes", response_model=BatchQuotesResponse)
async def get_batch_quotes(
    payload: BatchQuotesRequest,
    db: AsyncSession = Depends(get_db),
) -> BatchQuotesResponse:
    """Retrieve quotes in bulk for multiple stock instruments."""
    service = MarketDataService(db=db)
    return await service.get_quotes(payload.symbols, default_exchange=payload.exchange or "NSE")


MAX_STREAM_SYMBOLS = 150
STREAM_HEARTBEAT_SECONDS = 15.0


@router.get("/stream")
async def stream_live_prices(
    request: Request,
    symbols: str = Query(..., max_length=6000, description="Comma separated EXCHANGE:SYMBOL list"),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Server-Sent Events stream of live prices from the Live Price Agent.

    Events: ``snapshot`` (current price of every requested symbol, immediately),
    ``ticks`` (only symbols whose price/timestamp changed since the last sweep) and
    ``heartbeat`` (agent health every 15s, so the UI can tell "quiet market" from "dead feed").
    """
    keys = parse_keys(symbols.split(","))[:MAX_STREAM_SYMBOLS]
    if not keys:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="No symbols given")

    # Snapshot first (uses fresh agent ticks, fetches only what the agent doesn't have yet).
    service = MarketDataService(db=db)
    snapshot = await service.get_quotes([key_str(k) for k in keys])
    snapshot_payload = [q.model_dump(mode="json") for q in snapshot.quotes.values()]
    sub = live_price_agent.subscribe(keys)

    async def events():
        try:
            yield "retry: 3000\n\n"
            yield f"event: snapshot\ndata: {json.dumps(snapshot_payload)}\n\n"
            last_touch = time.time()
            while True:
                if await request.is_disconnected():
                    break
                try:
                    batch = await asyncio.wait_for(sub.queue.get(), timeout=STREAM_HEARTBEAT_SECONDS)
                    yield f"event: ticks\ndata: {json.dumps(batch)}\n\n"
                except asyncio.TimeoutError:
                    st = live_price_agent.status()
                    beat = {
                        "running": st["running"],
                        "market_open": st["market_open"],
                        "last_sweep_at": st["last_sweep_at"],
                        "consecutive_failures": st["consecutive_failures"],
                    }
                    yield f"event: heartbeat\ndata: {json.dumps(beat)}\n\n"
                if time.time() - last_touch > 60:
                    live_price_agent.touch(keys)  # keep these symbols hot while someone watches
                    last_touch = time.time()
        finally:
            live_price_agent.unsubscribe(sub)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


@router.get("/agent/status")
async def live_price_agent_status() -> dict:
    """Health of the Live Price Agent (sweep cadence, freshness, failures, tracked symbols)."""
    return live_price_agent.status()


@router.get("/history/{exchange}/{symbol}", response_model=HistoricalCandlesResponse)
async def get_historical_candles(
    exchange: str,
    symbol: str,
    interval: str = Query("1d", pattern="^(1m|5m|15m|30m|1h|1d|1w|1M)$"),
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    db: AsyncSession = Depends(get_db),
) -> HistoricalCandlesResponse:
    """Retrieve historical OHLCV candlestick bars for technical analysis and charting."""
    service = MarketDataService(db=db)
    return await service.get_historical_candles(
        exchange=exchange,
        symbol=symbol,
        interval=interval,
        from_date=from_date,
        to_date=to_date,
    )


@router.get("/intraday/{exchange}/{symbol}", response_model=HistoricalCandlesResponse)
async def get_intraday_candles(
    exchange: str,
    symbol: str,
    interval: str = Query("5m", pattern="^(1m|5m|15m|30m|1h)$"),
    db: AsyncSession = Depends(get_db),
) -> HistoricalCandlesResponse:
    """Retrieve current session intraday OHLCV candles."""
    service = MarketDataService(db=db)
    return await service.get_historical_candles(
        exchange=exchange,
        symbol=symbol,
        interval=interval,
        from_date=None,
        to_date=None,
    )


@router.websocket("/ws")
async def websocket_market_feed(websocket: WebSocket) -> None:
    """WebSocket feed for real-time stock ticks, subscription management, and heartbeats."""
    await ws_manager.connect(websocket)
    try:
        while True:
            raw_text = await websocket.receive_text()
            try:
                msg = json.loads(raw_text)
                action = msg.get("action", "").lower()

                if action == "subscribe":
                    symbols = msg.get("symbols", [])
                    res = await ws_manager.subscribe(websocket, symbols)
                    await websocket.send_text(json.dumps({"type": "subscription_result", "data": res}))

                elif action == "unsubscribe":
                    symbols = msg.get("symbols", [])
                    res = await ws_manager.unsubscribe(websocket, symbols)
                    await websocket.send_text(json.dumps({"type": "unsubscription_result", "data": res}))

                elif action == "ping":
                    await websocket.send_text(json.dumps({"type": "pong", "timestamp": datetime.now().isoformat()}))

                else:
                    await websocket.send_text(json.dumps({"type": "error", "message": f"Unknown action '{action}'"}))

            except json.JSONDecodeError:
                await websocket.send_text(json.dumps({"type": "error", "message": "Invalid JSON payload"}))

    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception as e:
        logger.error("WebSocket unexpected exception: %s", e)
        await ws_manager.disconnect(websocket)
