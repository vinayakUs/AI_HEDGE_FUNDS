from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any

from ai_hedge_funds.news_system.feeds.base import BaseRssFeed


class LiveMintMarketsFeed(BaseRssFeed):
    def __init__(
        self,
        url: str = "https://www.livemint.com/rss/markets",
        timeout: int = 10,
        retries: int = 3,
    ) -> None:
        super().__init__(url=url, source_name="livemint_markets", timeout=timeout, retries=retries)

    def source_name(self) -> str:
        return "livemint_markets"

    def _parse(self, xml: bytes) -> list[dict[str, Any]]:
        root = ET.fromstring(xml)
        items: list[dict[str, Any]] = []
        for item in root.findall(".//item"):
            items.append(
                {
                    "title": item.findtext("title", ""),
                    "link": item.findtext("link", ""),
                    "description": item.findtext("description"),
                    "published": item.findtext("pubDate"),
                    "guid": item.findtext("guid"),
                    "category": item.findtext("category"),
                }
            )
        return items
