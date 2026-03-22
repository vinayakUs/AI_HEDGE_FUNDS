from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, UTC


@dataclass(slots=True)
class RawNewsEvent:
    id: str = ""
    source: str = ""
    headline: str = ""
    body: str | None = None
    url: str = ""
    url_hash: str = ""
    published_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    collected_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    language: str = "en"
    symbols: list[str] | None = None
