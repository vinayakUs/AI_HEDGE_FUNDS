from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class StockQuote:
    symbol: str
    price: float
    open_price: float | None
    high_price: float | None
    low_price: float | None
    volume: int | None
    timestamp: datetime
    source: str
    currency: str | None
    market_state: str | None


@dataclass(frozen=True, slots=True)
class Instrument:
    instrument_id: int | None
    symbol: str
    name: str | None
    asset_type: str | None
    scope: str | None
    exchange: str | None
    base_currency: str | None
    country: str | None
