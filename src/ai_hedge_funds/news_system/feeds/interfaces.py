from __future__ import annotations

from abc import ABC, abstractmethod

from ai_hedge_funds.news_system.domain.rss_item import RssItem


class INewsFeed(ABC):
    @abstractmethod
    def source_name(self) -> str: ...

    @abstractmethod
    async def fetch(self) -> list[RssItem]: ...
