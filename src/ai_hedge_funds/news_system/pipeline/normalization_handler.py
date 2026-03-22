from __future__ import annotations

import re
from html.parser import HTMLParser

from ai_hedge_funds.news_system.domain.rss_item import RssItem
from ai_hedge_funds.news_system.domain.raw_news_event import RawNewsEvent
from ai_hedge_funds.news_system.pipeline.interfaces import IProcessingHandler


class _HTMLStripper(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def get_text(self) -> str:
        return "".join(self._parts)


def _strip_html(value: str | None) -> str | None:
    if not value:
        return value
    stripper = _HTMLStripper()
    try:
        stripper.feed(value)
    except Exception:
        return value
    text = stripper.get_text()
    text = re.sub(r"\s+", " ", text).strip()
    return text


class NormalizationHandler(IProcessingHandler):
    async def _process(self, item: RssItem) -> RssItem | RawNewsEvent | None:
        item.title = _strip_html(item.title) or ""
        item.description = _strip_html(item.description)
        return item
