from __future__ import annotations

from abc import ABC, abstractmethod

from ai_hedge_funds.news_system.domain.raw_news_event import RawNewsEvent


class INewsListener(ABC):
    @abstractmethod
    async def on_news(self, event: RawNewsEvent) -> None: ...
