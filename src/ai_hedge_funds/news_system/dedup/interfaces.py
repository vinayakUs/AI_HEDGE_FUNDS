from __future__ import annotations

from abc import ABC, abstractmethod


class IDedupStore(ABC):
    @abstractmethod
    async def is_seen(self, url_hash: str) -> bool: ...

    @abstractmethod
    async def mark_seen(self, url_hash: str, ttl_seconds: int) -> None: ...
