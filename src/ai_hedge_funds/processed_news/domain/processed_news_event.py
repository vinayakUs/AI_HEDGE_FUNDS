from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, UTC
from typing import Any


@dataclass(slots=True)
class SentimentResult:
    label: str
    score: float
    confidence: float
    method: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "score": round(self.score, 4),
            "confidence": round(self.confidence, 4),
            "method": self.method,
        }


@dataclass(slots=True)
class ProcessedNewsEvent:
    id: str = ""
    source: str = ""
    headline: str = ""
    body_rss: str | None = None
    body_full: str | None = None
    url: str = ""
    url_hash: str = ""
    published_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    collected_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    processed_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    language: str = "en"
    symbols: list[str] | None = None
    sectors: list[str] | None = None
    author: str | None = None
    sentiment: SentimentResult | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "source": self.source,
            "headline": self.headline,
            "body_rss": self.body_rss,
            "body_full": self.body_full,
            "url": self.url,
            "url_hash": self.url_hash,
            "published_at": self.published_at.isoformat(),
            "collected_at": self.collected_at.isoformat(),
            "processed_at": self.processed_at.isoformat(),
            "language": self.language,
            "symbols": self.symbols,
            "sectors": self.sectors,
            "author": self.author,
            "sentiment": self.sentiment.to_dict() if self.sentiment else None,
        }
