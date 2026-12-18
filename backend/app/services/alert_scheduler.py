import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.services.alert_service import AlertService

logger = logging.getLogger("trademind.alerts.scheduler")


class AlertScheduler:
    """
    Automated background worker for evaluating intelligent alert rules.
    - Singleton lifecycle tied to FastAPI lifespan.
    - Concurrency locks prevent duplicate workers.
    - Resilient error-handling logs exceptions and retries on next tick.
    """

    _instance: Optional["AlertScheduler"] = None

    def __new__(cls) -> "AlertScheduler":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._is_running = False
            cls._instance._task: Optional[asyncio.Task] = None
            cls._instance._interval_seconds = 60
            cls._instance._runs_count = 0
            cls._instance._started_at: Optional[datetime] = None
            cls._instance._last_run_at: Optional[datetime] = None
            cls._instance._last_error: Optional[str] = None
        return cls._instance

    @property
    def is_running(self) -> bool:
        return self._is_running

    async def start(self, interval_seconds: int = 60) -> None:
        """Starts background evaluation loop if not already running."""
        if settings.ENVIRONMENT == "test":
            logger.info("AlertScheduler disabled in test environment.")
            return

        if self._is_running:
            logger.warning("AlertScheduler is already running; skipping duplicate start.")
            return

        self._is_running = True
        self._interval_seconds = interval_seconds
        self._started_at = datetime.now(timezone.utc)
        self._task = asyncio.create_task(self._run_loop())
        logger.info(f"AlertScheduler started with evaluation interval: {interval_seconds}s.")

    async def stop(self) -> None:
        """Gracefully halts background evaluation worker."""
        if not self._is_running:
            return

        self._is_running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("AlertScheduler stopped.")

    async def _run_loop(self) -> None:
        """Internal asynchronous polling loop."""
        while self._is_running:
            try:
                await self.trigger_tick()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self._last_error = str(e)
                logger.error(f"Error in AlertScheduler evaluation tick: {e}", exc_info=True)

            try:
                await asyncio.sleep(self._interval_seconds)
            except asyncio.CancelledError:
                break

    async def trigger_tick(self) -> Dict[str, Any]:
        """Executes a single evaluation pass across all active alerts."""
        async with AsyncSessionLocal() as db:
            result = await AlertService.evaluate_active_alerts(db)
            self._runs_count += 1
            self._last_run_at = datetime.now(timezone.utc)
            self._last_error = None
            return result

    def get_status(self) -> Dict[str, Any]:
        """Returns diagnostic and health status of the background scheduler."""
        now_dt = datetime.now(timezone.utc)
        uptime = (now_dt - self._started_at).total_seconds() if self._started_at else 0.0

        return {
            "is_running": self._is_running,
            "interval_seconds": self._interval_seconds,
            "runs_count": self._runs_count,
            "started_at": self._started_at.isoformat() if self._started_at else None,
            "last_run_at": self._last_run_at.isoformat() if self._last_run_at else None,
            "last_error": self._last_error,
            "uptime_seconds": round(uptime, 1),
            "status": "RUNNING" if self._is_running else "STOPPED",
        }


alert_scheduler = AlertScheduler()
