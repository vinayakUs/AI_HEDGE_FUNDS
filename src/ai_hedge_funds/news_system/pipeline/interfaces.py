from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TypeVar

from ai_hedge_funds.news_system.domain.rss_item import RssItem
from ai_hedge_funds.news_system.domain.raw_news_event import RawNewsEvent

T = TypeVar("T")


class IProcessingHandler(ABC):
    def __init__(self) -> None:
        self._next: IProcessingHandler | None = None

    def set_next(self, handler: IProcessingHandler) -> IProcessingHandler:
        self._next = handler
        return handler

    async def handle(self, item: RssItem) -> RawNewsEvent | None:
        result = await self._process(item)
        if result is None:
            return None
        if self._next:
            return await self._next.handle(result)
        return result

    @abstractmethod
    async def _process(self, item: RssItem) -> RssItem | RawNewsEvent | None: ...
