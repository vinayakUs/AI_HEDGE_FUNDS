from __future__ import annotations

import re
from html.parser import HTMLParser

from ai_hedge_funds.news_system.news_scraper.domain import ScraperResult
from ai_hedge_funds.news_system.news_scraper.interfaces import IArticleExtractor


class _TextExtractor(HTMLParser):
    SKIP_TAGS = {"script", "style", "nav", "footer", "header", "aside", "noscript", "svg"}

    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []
        self._skip_depth = 0
        self._in_article = False
        self._in_p = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            self._skip_depth += 1
        if tag == "article":
            self._in_article = True
        if tag == "p":
            self._in_p = True

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self.SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        if tag == "article":
            self._in_article = False
        if tag == "p":
            self._in_p = False
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        text = data.strip()
        if text:
            self._parts.append(text)

    def get_text(self) -> str:
        raw = " ".join(self._parts)
        raw = re.sub(r"\n\s*\n", "\n\n", raw)
        raw = re.sub(r"  +", " ", raw)
        return raw.strip()


class RegexExtractor(IArticleExtractor):
    NAME = "regex"

    def extract(self, html: str, url: str) -> ScraperResult:
        headline = ""
        title_match = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
        if title_match:
            headline = re.sub(r"<[^>]+>", "", title_match.group(1)).strip()

        og_title = re.search(
            r'<meta[^>]*property=["\']og:title["\'][^>]*content=["\'](.*?)["\']',
            html,
            re.IGNORECASE,
        )
        if og_title:
            headline = og_title.group(1).strip()

        extractor = _TextExtractor()
        try:
            extractor.feed(html)
        except Exception:
            pass

        body = extractor.get_text()

        if not body or len(body) < 50:
            return ScraperResult(
                url=url,
                headline=headline,
                success=False,
                error="regex extractor found no meaningful content",
                extractor_used=self.NAME,
            )

        return ScraperResult(
            url=url,
            headline=headline,
            body=body,
            success=True,
            extractor_used=self.NAME,
        )
