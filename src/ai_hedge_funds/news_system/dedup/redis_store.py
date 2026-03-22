from __future__ import annotations

import logging

from ai_hedge_funds.news_system.dedup.interfaces import IDedupStore

logger = logging.getLogger(__name__)


class RedisDedupStore(IDedupStore):
    def __init__(self, redis_url: str) -> None:
        self._redis_url = redis_url
        self._client = None

    def _get_client(self):
        if self._client is not None:
            return self._client

        try:
            import redis

            self._client = redis.from_url(self._redis_url, decode_responses=True)
            self._client.ping()
        except ImportError:
            raise RuntimeError("redis package not installed. pip install redis")
        except Exception as exc:
            raise RuntimeError(f"Cannot connect to Redis at {self._redis_url}: {exc}") from exc

        return self._client

    async def is_seen(self, url_hash: str) -> bool:
        try:
            client = self._get_client()
            key = f"raw.news.dedup:{url_hash}"
            return client.exists(key) > 0
        except Exception as exc:
            logger.warning("Redis is_seen failed, allowing through: %s", exc)
            return False

    async def mark_seen(self, url_hash: str, ttl_seconds: int) -> None:
        try:
            client = self._get_client()
            key = f"raw.news.dedup:{url_hash}"
            client.setex(key, ttl_seconds, "1")
        except Exception as exc:
            logger.warning("Redis mark_seen failed: %s", exc)
