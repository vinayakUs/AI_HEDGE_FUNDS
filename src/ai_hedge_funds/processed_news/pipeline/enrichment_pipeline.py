from __future__ import annotations

import logging
from datetime import datetime, UTC
from typing import Any

from ai_hedge_funds.processed_news.domain.processed_news_event import ProcessedNewsEvent, SentimentResult
from ai_hedge_funds.processed_news.enrichers.interfaces import IEnricher

logger = logging.getLogger(__name__)


class EnrichmentPipeline:
    def __init__(self, enrichers: list[IEnricher]) -> None:
        self._enrichers = enrichers

    async def process(self, raw: dict[str, Any]) -> ProcessedNewsEvent:
        data = dict(raw)

        for enricher in self._enrichers:
            try:
                data = await enricher.enrich(data)
            except Exception as exc:
                logger.error("Enricher %s failed: %s", type(enricher).__name__, exc)

        sentiment_data = data.get("sentiment")
        sentiment = None
        if isinstance(sentiment_data, SentimentResult):
            sentiment = sentiment_data

        return ProcessedNewsEvent(
            id=data.get("id", ""),
            source=data.get("source", ""),
            headline=data.get("headline", ""),
            body_rss=data.get("body_rss") or data.get("body"),
            body_full=data.get("body_full"),
            url=data.get("url", ""),
            url_hash=data.get("url_hash", ""),
            published_at=data.get("published_at", datetime.now(UTC)),
            collected_at=data.get("collected_at", datetime.now(UTC)),
            processed_at=datetime.now(UTC),
            language=data.get("language", "en"),
            symbols=data.get("symbols"),
            sectors=data.get("sectors"),
            author=data.get("author"),
            sentiment=sentiment,
        )
