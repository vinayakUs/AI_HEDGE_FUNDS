from __future__ import annotations

import logging

from ai_hedge_funds.news_system.domain.rss_item import RssItem
from ai_hedge_funds.news_system.domain.raw_news_event import RawNewsEvent
from ai_hedge_funds.news_system.news_scraper.scraper import NewsScraper
from ai_hedge_funds.news_system.pipeline.interfaces import IProcessingHandler

logger = logging.getLogger(__name__)


class ScraperHandler(IProcessingHandler):
    def __init__(self, scraper: NewsScraper | None = None) -> None:
        super().__init__()
        self._scraper = scraper or NewsScraper()

    async def _process(self, item: RssItem | RawNewsEvent) -> RssItem | RawNewsEvent | None:
        if isinstance(item, RssItem):
            return item

        if not isinstance(item, RawNewsEvent):
            return item

        url = item.url
        if not url:
            return item

        result = await self._scraper.scrape(url)

        if result.success and result.body:
            item.body = result.body
            if result.headline and not item.headline:
                item.headline = result.headline
            logger.info("Scraped full body for %s (%d chars)", url, len(result.body))
        else:
            logger.warning("Scraper failed for %s: %s", url, result.error)

        return item
