from __future__ import annotations

import time

from ai_hedge_funds.news_system.dedup.interfaces import IDedupStore


class InMemoryDedupStore(IDedupStore):
    def __init__(self) -> None:
        self._seen: dict[str, float] = {}

    async def is_seen(self, url_hash: str) -> bool:
        expiry = self._seen.get(url_hash)
        if expiry is None:
            return False
        if time.time() > expiry:
            del self._seen[url_hash]
            return False
        return True

    async def mark_seen(self, url_hash: str, ttl_seconds: int) -> None:
        self._seen[url_hash] = time.time() + ttl_seconds
