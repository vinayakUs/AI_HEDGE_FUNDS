from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ai_hedge_funds.market_system.domain.entities import StockQuote


@dataclass(frozen=True, slots=True)
class CollectionBatch:
    quotes: list[StockQuote]


class MarketDataProvider(Protocol):
    def fetch_quotes(self, symbols: list[str]) -> CollectionBatch:
        """Fetch quotes from a market data source."""
        ...


class QuotePublisher(Protocol):
    def publish(self, quotes: list[StockQuote]) -> None:
        """Publish normalized quotes to an external system."""
        ...

class SymbolProvider(Protocol):
    def list_symbols(self) -> list[str]:
        """Return symbols that should be collected."""
        ...
