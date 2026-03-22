from __future__ import annotations

from ai_hedge_funds.news_system.dedup.interfaces import IDedupStore
from ai_hedge_funds.news_system.dedup.memory_store import InMemoryDedupStore
from ai_hedge_funds.news_system.dedup.file_store import FileDedupStore

__all__ = ["IDedupStore", "InMemoryDedupStore", "FileDedupStore"]
