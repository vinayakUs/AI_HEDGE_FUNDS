from __future__ import annotations

import logging

import trafilatura

from ai_hedge_funds.news_system.news_scraper.domain import ScraperResult
from ai_hedge_funds.news_system.news_scraper.interfaces import IArticleExtractor

logger = logging.getLogger(__name__)


class TrafilaturaExtractor(IArticleExtractor):
    NAME = "trafilatura"

    def extract(self, html: str, url: str) -> ScraperResult:
        try:
            downloaded = trafilatura.extract(
                html,
                url=url,
                include_comments=False,
                include_tables=True,
                favor_recall=True,
            )
        except Exception as exc:
            logger.warning("trafilatura extraction failed for %s: %s", url, exc)
            return ScraperResult(url=url, success=False, error=str(exc), extractor_used=self.NAME)

        if not downloaded or len(downloaded.strip()) < 50:
            return ScraperResult(
                url=url,
                success=False,
                error="trafilatura returned empty or too short",
                extractor_used=self.NAME,
            )

        headline = ""
        author = None

        try:
            from trafilatura.metadata import extract_metadata
            metadata = extract_metadata(html, url)
            if metadata:
                headline = metadata.title or ""
                author = metadata.author
        except Exception:
            pass

        return ScraperResult(
            url=url,
            headline=headline,
            body=downloaded.strip(),
            author=author,
            success=True,
            extractor_used=self.NAME,
        )
