from __future__ import annotations

import asyncio
import logging

from ai_hedge_funds.news_system.news_scraper.domain import ScraperResult
from ai_hedge_funds.news_system.news_scraper.http_client import HttpClient
from ai_hedge_funds.news_system.news_scraper.interfaces import IArticleExtractor
from ai_hedge_funds.news_system.news_scraper.trafilatura_extractor import TrafilaturaExtractor
from ai_hedge_funds.news_system.news_scraper.readability_extractor import ReadabilityExtractor
from ai_hedge_funds.news_system.news_scraper.regex_extractor import RegexExtractor

logger = logging.getLogger(__name__)


class NewsScraper:
    def __init__(
        self,
        extractors: list[IArticleExtractor] | None = None,
        http_client: HttpClient | None = None,
    ) -> None:
        self._extractors = extractors or self._default_extractors()
        self._http_client = http_client or HttpClient()

    @staticmethod
    def _default_extractors() -> list[IArticleExtractor]:
        return [
            TrafilaturaExtractor(),
            ReadabilityExtractor(),
            RegexExtractor(),
        ]

    async def scrape(self, url: str) -> ScraperResult:
        try:
            html = await self._http_client.fetch(url)
        except Exception as exc:
            logger.error("HTTP fetch failed for %s: %s", url, exc)
            return ScraperResult(url=url, success=False, error=f"fetch failed: {exc}")

        for extractor in self._extractors:
            result = extractor.extract(html, url)
            if result.success:
                logger.info("Extracted %d chars from %s using %s", len(result.body), url, result.extractor_used)
                return result
            logger.debug("Extractor %s failed for %s: %s", result.extractor_used, url, result.error)

        return ScraperResult(
            url=url,
            success=False,
            error="all extractors failed",
        )

    async def scrape_many(self, urls: list[str]) -> list[ScraperResult]:
        tasks = [self.scrape(url) for url in urls]
        return await asyncio.gather(*tasks, return_exceptions=False)
