from __future__ import annotations

from ai_hedge_funds.news_system.domain.rss_item import RssItem
from ai_hedge_funds.news_system.domain.raw_news_event import RawNewsEvent
from ai_hedge_funds.news_system.pipeline.interfaces import IProcessingHandler
from ai_hedge_funds.news_system.dedup.interfaces import IDedupStore


class DeduplicationHandler(IProcessingHandler):
    def __init__(self, store: IDedupStore) -> None:
        super().__init__()
        self._store = store

    async def _process(self, item: RssItem) -> RssItem | RawNewsEvent | None:
        url_hash = self._compute_hash(item.link)
        if await self._store.is_seen(url_hash):
            return None
        return item

    @staticmethod
    def _compute_hash(url: str) -> str:
        import hashlib

        return hashlib.sha256(url.encode()).hexdigest()
