from __future__ import annotations

import logging
from typing import Any

from ai_hedge_funds.news_system.news_scraper.http_client import HttpClient
from ai_hedge_funds.news_system.news_scraper.scraper import NewsScraper
from ai_hedge_funds.processed_news.enrichers.interfaces import IEnricher

logger = logging.getLogger(__name__)


class ScraperEnricher(IEnricher):
    def __init__(self, scraperapi_key: str = "", min_body_length: int = 500) -> None:
        http_client = HttpClient(scraperapi_key=scraperapi_key)
        self._scraper = NewsScraper(http_client=http_client)
        self._min_body_length = min_body_length

    async def enrich(self, data: dict[str, Any]) -> dict[str, Any]:
        url = data.get("url", "")
        body_rss = data.get("body") or ""

        if len(body_rss) >= self._min_body_length:
            data["body_rss"] = body_rss
            data["body_full"] = None
            return data

        if not url:
            data["body_rss"] = body_rss
            data["body_full"] = None
            return data

        try:
            result = await self._scraper.scrape(url)
            if result.success and result.body:
                data["body_rss"] = body_rss
                data["body_full"] = result.body
                if result.author:
                    data["author"] = result.author
            else:
                logger.warning("Scrape failed for %s: %s", url, result.error)
                data["body_rss"] = body_rss
                data["body_full"] = None
        except Exception as exc:
            logger.error("Scrape error for %s: %s", url, exc)
            data["body_rss"] = body_rss
            data["body_full"] = None

        return data
