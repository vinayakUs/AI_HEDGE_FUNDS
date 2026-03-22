from __future__ import annotations

from abc import ABC, abstractmethod

from ai_hedge_funds.news_system.news_scraper.domain import ScraperResult


class IArticleExtractor(ABC):
    @abstractmethod
    def extract(self, html: str, url: str) -> ScraperResult: ...
