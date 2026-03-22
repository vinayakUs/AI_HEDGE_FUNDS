from __future__ import annotations

import logging
from abc import abstractmethod
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from ai_hedge_funds.news_system.domain.rss_item import RssItem
from ai_hedge_funds.news_system.feeds.interfaces import INewsFeed

logger = logging.getLogger(__name__)


class BaseRssFeed(INewsFeed):
    def __init__(self, url: str, source_name: str, timeout: int = 10, retries: int = 3) -> None:
        self._url = url
        self._source = source_name
        self._timeout = timeout
        self._retries = retries

    async def fetch(self) -> list[RssItem]:
        try:
            xml_bytes = await self._download()
        except Exception as exc:
            logger.warning("Failed to download %s: %s", self._source, exc)
            return []

        try:
            raw_items = self._parse(xml_bytes)
        except Exception as exc:
            logger.warning("Failed to parse %s XML: %s", self._source, exc)
            return []

        return [self._normalize(item) for item in raw_items]

    async def _download(self) -> bytes:
        last_exc: Exception | None = None
        for attempt in range(1, self._retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.get(
                        self._url,
                        headers={"User-Agent": "AIHedgeFunds/1.0"},
                    )
                    resp.raise_for_status()
                    return resp.content
            except Exception as exc:
                last_exc = exc
                logger.debug(
                    "Attempt %d/%d failed for %s: %s",
                    attempt,
                    self._retries,
                    self._source,
                    exc,
                )
        raise RuntimeError(f"All {self._retries} attempts failed for {self._source}") from last_exc

    @abstractmethod
    def _parse(self, xml: bytes) -> list[dict[str, Any]]: ...

    def _normalize(self, raw: dict[str, Any]) -> RssItem:
        return RssItem(
            title=raw.get("title", ""),
            link=raw.get("link", ""),
            description=raw.get("description"),
            published_at=self._parse_date(raw.get("published")),
            source=self._source,
            category=raw.get("category"),
            guid=raw.get("guid"),
            symbols=raw.get("symbols"),
        )

    def _parse_date(self, value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            return parsedate_to_datetime(value)
        except (ValueError, TypeError):
            try:
                return datetime.fromisoformat(value)
            except (ValueError, TypeError):
                return None
