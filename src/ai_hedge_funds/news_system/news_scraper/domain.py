from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, UTC


@dataclass(slots=True)
class ScraperResult:
    url: str = ""
    headline: str = ""
    body: str = ""
    author: str | None = None
    published_at: datetime | None = None
    language: str = "en"
    success: bool = True
    error: str | None = None
    extractor_used: str = ""
    scraped_at: datetime = field(default_factory=lambda: datetime.now(UTC))
