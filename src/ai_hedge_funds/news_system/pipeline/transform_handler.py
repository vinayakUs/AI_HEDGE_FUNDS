from __future__ import annotations

import hashlib
from datetime import datetime, UTC
from uuid import uuid4

from ai_hedge_funds.news_system.domain.rss_item import RssItem
from ai_hedge_funds.news_system.domain.raw_news_event import RawNewsEvent
from ai_hedge_funds.news_system.pipeline.interfaces import IProcessingHandler


class TransformHandler(IProcessingHandler):
    async def _process(self, item: RssItem) -> RssItem | RawNewsEvent | None:
        return RawNewsEvent(
            id=str(uuid4()),
            source=item.source,
            headline=item.title,
            body=item.description,
            url=item.link,
            url_hash=hashlib.sha256(item.link.encode()).hexdigest(),
            published_at=item.published_at or datetime.now(UTC),
            collected_at=datetime.now(UTC),
            language="en",
            symbols=item.symbols,
        )
