from __future__ import annotations

import logging

from ai_hedge_funds.news_system.domain.raw_news_event import RawNewsEvent
from ai_hedge_funds.news_system.events.interfaces import INewsListener

logger = logging.getLogger(__name__)


class NewsEventBus:
    def __init__(self) -> None:
        self._listeners: list[INewsListener] = []

    def subscribe(self, listener: INewsListener) -> None:
        self._listeners.append(listener)

    async def publish(self, event: RawNewsEvent) -> None:
        for listener in self._listeners:
            try:
                await listener.on_news(event)
            except Exception as exc:
                logger.error("Listener %s failed: %s", type(listener).__name__, exc)
