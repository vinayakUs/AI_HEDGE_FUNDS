from __future__ import annotations

import logging
import re
from html.parser import HTMLParser

from ai_hedge_funds.news_system.news_scraper.domain import ScraperResult
from ai_hedge_funds.news_system.news_scraper.interfaces import IArticleExtractor

logger = logging.getLogger(__name__)


class _HTMLStripper(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def get_text(self) -> str:
        return " ".join(self._parts)


def _strip_html_tags(html: str) -> str:
    stripper = _HTMLStripper()
    try:
        stripper.feed(html)
    except Exception:
        return ""
    text = stripper.get_text()
    return re.sub(r"\s+", " ", text).strip()


class ReadabilityExtractor(IArticleExtractor):
    NAME = "readability"

    def extract(self, html: str, url: str) -> ScraperResult:
        try:
            from readability import Document
        except ImportError:
            return ScraperResult(
                url=url,
                success=False,
                error="readability-lxml not installed",
                extractor_used=self.NAME,
            )

        try:
            doc = Document(html)
            summary_html = doc.summary()
            body = _strip_html_tags(summary_html)
            headline = doc.title() or ""

            if not body or len(body) < 50:
                return ScraperResult(
                    url=url,
                    success=False,
                    error="readability returned empty or too short",
                    extractor_used=self.NAME,
                )

            return ScraperResult(
                url=url,
                headline=headline,
                body=body,
                success=True,
                extractor_used=self.NAME,
            )
        except Exception as exc:
            logger.warning("readability extraction failed for %s: %s", url, exc)
            return ScraperResult(url=url, success=False, error=str(exc), extractor_used=self.NAME)
