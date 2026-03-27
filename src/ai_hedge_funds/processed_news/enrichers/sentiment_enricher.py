from __future__ import annotations

import logging
from typing import Any

from ai_hedge_funds.processed_news.domain.processed_news_event import SentimentResult
from ai_hedge_funds.processed_news.enrichers.interfaces import IEnricher
from ai_hedge_funds.sentiment_system.scorers.finbert_scorer import FinbertScorer

logger = logging.getLogger(__name__)


class SentimentEnricher(IEnricher):
    def __init__(self, model_name: str = "ProsusAI/finbert", device: str = "auto") -> None:
        self._scorer = FinbertScorer(model_name=model_name, device=device)

    async def enrich(self, data: dict[str, Any]) -> dict[str, Any]:
        headline = data.get("headline", "") or ""
        body = data.get("body_full") or data.get("body") or ""

        if not headline:
            data["sentiment"] = SentimentResult(
                label="neutral", score=0.0, confidence=0.0, method="finbert"
            )
            return data

        try:
            import asyncio
            result = await asyncio.to_thread(self._scorer.score, headline, body)
            data["sentiment"] = SentimentResult(
                label=result.label,
                score=result.score,
                confidence=result.confidence,
                method=result.method,
            )
        except Exception as exc:
            logger.error("Sentiment scoring failed: %s", exc)
            data["sentiment"] = SentimentResult(
                label="neutral", score=0.0, confidence=0.0, method="finbert"
            )

        return data
