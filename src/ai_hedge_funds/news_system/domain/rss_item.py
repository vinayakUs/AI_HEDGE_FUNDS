from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class RssItem:
    title: str
    link: str
    description: str | None
    published_at: datetime | None
    source: str
    category: str | None
    guid: str | None
    symbols: list[str] | None = None
