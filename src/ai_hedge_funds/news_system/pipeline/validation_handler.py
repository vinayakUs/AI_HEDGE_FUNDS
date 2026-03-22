from __future__ import annotations

from ai_hedge_funds.news_system.domain.rss_item import RssItem
from ai_hedge_funds.news_system.domain.raw_news_event import RawNewsEvent
from ai_hedge_funds.news_system.pipeline.interfaces import IProcessingHandler


class ValidationHandler(IProcessingHandler):
    async def _process(self, item: RssItem) -> RssItem | RawNewsEvent | None:
        if not item.title or not item.title.strip():
            return None
        if not item.link or not item.link.strip():
            return None
        if not item.link.startswith(("http://", "https://")):
            return None
        return item
