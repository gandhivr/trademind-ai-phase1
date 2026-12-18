"""Background warm-up of AI analyses for the most-viewed stocks.

The forecast needs ~50 s of CPU on the free hosting plan. Daily-candle analyses only change
once a day, so we compute them in the background (one at a time, spaced out) and keep them
in the cache. Opening a popular stock then returns instantly instead of waiting.
"""
from __future__ import annotations

import asyncio
import logging
from typing import List, Optional, Tuple

from app.db.session import AsyncSessionLocal

logger = logging.getLogger(__name__)

WARM_UNIVERSE: List[Tuple[str, str]] = [("NSE", s) for s in (
    "COCHINSHIP", "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "BHARTIARTL", "SBIN", "ITC", "LT",
    "KOTAKBANK", "AXISBANK", "MARUTI", "SUNPHARMA", "TITAN", "BAJFINANCE", "HAL", "BEL", "NTPC", "TATASTEEL",
)]
WARM_HORIZON = "5d"
FIRST_RUN_DELAY_SECONDS = 90          # let the server finish starting and answer health checks
PAUSE_BETWEEN_STOCKS_SECONDS = 15     # leave CPU free for real user requests
CYCLE_SECONDS = 50 * 60               # cache lives 60 min, refresh slightly before it expires


class AnalysisWarmer:
    def __init__(self) -> None:
        self._task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run(), name="analysis-warmer")

    async def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass

    async def _run(self) -> None:
        # Imported lazily so a problem in the AI stack can never stop the API from starting.
        from app.services.ai_service import AIService

        await asyncio.sleep(FIRST_RUN_DELAY_SECONDS)
        while True:
            for exchange, symbol in WARM_UNIVERSE:
                try:
                    async with AsyncSessionLocal() as session:
                        await AIService(db=session).get_stock_analysis(exchange, symbol, WARM_HORIZON)
                    logger.info("Warmed AI analysis for %s:%s", exchange, symbol)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:  # keep the loop alive whatever happens
                    logger.warning("Warm-up failed for %s:%s: %s", exchange, symbol, exc)
                await asyncio.sleep(PAUSE_BETWEEN_STOCKS_SECONDS)
            await asyncio.sleep(CYCLE_SECONDS)


analysis_warmer = AnalysisWarmer()
