from __future__ import annotations

from typing import Protocol

from ai_hedge_funds.sentiment_system.domain.sentiment_result import SentimentResult


class ISentimentScorer(Protocol):
    def score(self, headline: str, body: str | None = None) -> SentimentResult: ...

    def score_many(
        self, items: list[tuple[str, str | None]]
    ) -> list[SentimentResult]: ...
