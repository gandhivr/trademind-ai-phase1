"""Redis Cache Manager with automatic in-memory TTL dictionary fallback.

Ensures zero crashes when Redis is offline during local testing or standalone environments,
while taking advantage of fast shared Redis caching when available.
"""
import asyncio
import logging
import time
from typing import Any, Dict, Optional, Tuple
from app.core.config import settings

logger = logging.getLogger(__name__)


class InMemoryCache:
    """Thread-safe, asyncio-compatible in-memory cache with TTL support."""

    def __init__(self) -> None:
        self._store: Dict[str, Tuple[str, float]] = {}  # key -> (value, expire_at)
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> Optional[str]:
        async with self._lock:
            if key not in self._store:
                return None
            val, expire_at = self._store[key]
            if expire_at > 0 and time.time() > expire_at:
                del self._store[key]
                return None
            return val

    async def set(self, key: str, value: str, ttl_seconds: Optional[int] = None) -> bool:
        async with self._lock:
            expire_at = (time.time() + ttl_seconds) if ttl_seconds and ttl_seconds > 0 else 0.0
            self._store[key] = (value, expire_at)
            return True

    async def delete(self, key: str) -> bool:
        async with self._lock:
            if key in self._store:
                del self._store[key]
                return True
            return False

    async def exists(self, key: str) -> bool:
        val = await self.get(key)
        return val is not None

    async def clear_pattern(self, pattern: str) -> int:
        async with self._lock:
            prefix = pattern.replace("*", "")
            keys_to_del = [k for k in self._store.keys() if k.startswith(prefix)]
            for k in keys_to_del:
                del self._store[k]
            return len(keys_to_del)

    async def size(self) -> int:
        async with self._lock:
            # Clean up expired first
            now = time.time()
            expired = [k for k, (_, exp) in self._store.items() if exp > 0 and exp < now]
            for k in expired:
                del self._store[k]
            return len(self._store)


class CacheService:
    """Unified caching service connecting to Redis with graceful fallback to InMemoryCache."""

    def __init__(self) -> None:
        self._in_memory = InMemoryCache()
        self._redis_client: Any = None
        self._use_redis: bool = False
        self._initialized: bool = False

    async def initialize(self) -> None:
        """Attempt connection to Redis; fall back to in-memory on failure."""
        if self._initialized:
            return

        try:
            import redis.asyncio as aioredis
            redis_client = aioredis.from_url(
                settings.REDIS_URL,
                socket_connect_timeout=1.0,
                socket_timeout=1.0,
                decode_responses=True,
            )
            await redis_client.ping()
            self._redis_client = redis_client
            self._use_redis = True
            logger.info("Connected to Redis cache at %s", settings.REDIS_URL)
        except Exception as e:
            self._use_redis = False
            self._redis_client = None
            logger.warning("Redis unavailable (%s). Falling back to in-memory cache.", e)

        self._initialized = True

    async def get(self, key: str) -> Optional[str]:
        if not self._initialized:
            await self.initialize()

        if self._use_redis and self._redis_client:
            try:
                return await self._redis_client.get(key)
            except Exception as e:
                logger.debug("Redis get error for key %s: %s; falling back to in-memory", key, e)
                return await self._in_memory.get(key)

        return await self._in_memory.get(key)

    async def set(self, key: str, value: str, ttl_seconds: Optional[int] = None) -> bool:
        if not self._initialized:
            await self.initialize()

        if self._use_redis and self._redis_client:
            try:
                if ttl_seconds and ttl_seconds > 0:
                    await self._redis_client.setex(key, ttl_seconds, value)
                else:
                    await self._redis_client.set(key, value)
                return True
            except Exception as e:
                logger.debug("Redis set error for key %s: %s; storing in memory", key, e)

        return await self._in_memory.set(key, value, ttl_seconds)

    async def delete(self, key: str) -> bool:
        if not self._initialized:
            await self.initialize()

        deleted = False
        if self._use_redis and self._redis_client:
            try:
                res = await self._redis_client.delete(key)
                deleted = bool(res)
            except Exception:
                pass

        mem_deleted = await self._in_memory.delete(key)
        return deleted or mem_deleted

    async def exists(self, key: str) -> bool:
        if not self._initialized:
            await self.initialize()

        if self._use_redis and self._redis_client:
            try:
                res = await self._redis_client.exists(key)
                return bool(res)
            except Exception:
                pass

        return await self._in_memory.exists(key)

    async def clear_pattern(self, pattern: str) -> int:
        if not self._initialized:
            await self.initialize()

        count = 0
        if self._use_redis and self._redis_client:
            try:
                keys = await self._redis_client.keys(pattern)
                if keys:
                    count = await self._redis_client.delete(*keys)
            except Exception:
                pass

        mem_count = await self._in_memory.clear_pattern(pattern)
        return max(count, mem_count)

    async def get_health(self) -> Dict[str, Any]:
        """Return cache health status and backend type."""
        if not self._initialized:
            await self.initialize()

        status = {
            "backend": "redis" if self._use_redis else "in_memory",
            "redis_connected": self._use_redis,
            "in_memory_keys": await self._in_memory.size(),
        }
        return status

    async def close(self) -> None:
        """Close client connections cleanly."""
        if self._redis_client:
            try:
                await self._redis_client.close()
            except Exception:
                pass
            self._redis_client = None
            self._use_redis = False
            self._initialized = False


# Global singleton cache instance
cache_service = CacheService()
