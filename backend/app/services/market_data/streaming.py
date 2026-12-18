"""Market Data WebSocket Streaming Manager.

Orchestrates real-time client WebSocket connections, subscription multiplexing,
heartbeats, and live quote delivery.
"""
import asyncio
import json
import logging
from typing import Any, Dict, List, Set
from fastapi import WebSocket
from app.core.config import settings

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages active WebSocket client connections and symbol subscriptions."""

    def __init__(self) -> None:
        # Client websocket -> Set of subscribed "EXCHANGE:SYMBOL" strings
        self.active_connections: Dict[WebSocket, Set[str]] = {}
        # "EXCHANGE:SYMBOL" -> Set of WebSockets subscribed
        self.symbol_subscribers: Dict[str, Set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self.active_connections[websocket] = set()
        logger.info("WebSocket client connected. Active: %d", len(self.active_connections))

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            if websocket in self.active_connections:
                subs = self.active_connections.pop(websocket)
                for sym in subs:
                    if sym in self.symbol_subscribers:
                        self.symbol_subscribers[sym].discard(websocket)
                        if not self.symbol_subscribers[sym]:
                            del self.symbol_subscribers[sym]
        logger.info("WebSocket client disconnected. Active: %d", len(self.active_connections))

    async def subscribe(self, websocket: WebSocket, symbols: List[str]) -> Dict[str, Any]:
        """Subscribe client to symbols, enforcing per-client subscription limit."""
        async with self._lock:
            if websocket not in self.active_connections:
                return {"status": "error", "message": "Connection not registered"}

            current_subs = self.active_connections[websocket]
            max_subs = settings.MARKET_DATA_MAX_WS_SUBSCRIPTIONS_PER_USER

            added: List[str] = []
            rejected: List[str] = []

            for sym in symbols:
                norm = sym.upper().strip()
                if not norm:
                    continue
                if len(current_subs) >= max_subs:
                    rejected.append(norm)
                    continue

                current_subs.add(norm)
                if norm not in self.symbol_subscribers:
                    self.symbol_subscribers[norm] = set()
                self.symbol_subscribers[norm].add(websocket)
                added.append(norm)

            return {
                "action": "subscribe",
                "subscribed": added,
                "rejected": rejected,
                "total_subscriptions": len(current_subs),
                "limit": max_subs,
            }

    async def unsubscribe(self, websocket: WebSocket, symbols: List[str]) -> Dict[str, Any]:
        async with self._lock:
            if websocket not in self.active_connections:
                return {"status": "error", "message": "Connection not registered"}

            current_subs = self.active_connections[websocket]
            removed: List[str] = []

            for sym in symbols:
                norm = sym.upper().strip()
                if norm in current_subs:
                    current_subs.remove(norm)
                    if norm in self.symbol_subscribers:
                        self.symbol_subscribers[norm].discard(websocket)
                        if not self.symbol_subscribers[norm]:
                            del self.symbol_subscribers[norm]
                    removed.append(norm)

            return {
                "action": "unsubscribe",
                "unsubscribed": removed,
                "total_subscriptions": len(current_subs),
            }

    async def broadcast_tick(self, exchange: str, symbol: str, quote_data: Dict[str, Any]) -> int:
        """Broadcast live tick to all subscribers of this exchange:symbol."""
        key = f"{exchange.upper()}:{symbol.upper()}"
        targets: List[WebSocket] = []

        async with self._lock:
            if key in self.symbol_subscribers:
                targets = list(self.symbol_subscribers[key])

        if not targets:
            return 0

        payload = json.dumps({"type": "tick", "data": quote_data}, default=str)
        disconnections: List[WebSocket] = []

        for ws in targets:
            try:
                await ws.send_text(payload)
            except Exception:
                disconnections.append(ws)

        for ws in disconnections:
            await self.disconnect(ws)

        return len(targets) - len(disconnections)

    def get_stats(self) -> Dict[str, Any]:
        return {
            "total_clients": len(self.active_connections),
            "subscribed_symbols_count": len(self.symbol_subscribers),
        }


# Global singleton connection manager
ws_manager = ConnectionManager()
