from __future__ import annotations

from dataclasses import dataclass
import logging

from ai_hedge_funds.market_system.abstractions.interfaces import (
    MarketDataProvider,
    QuotePublisher,
    SymbolProvider,
)


@dataclass(slots=True)
class CollectQuotesUseCase:
    symbols: SymbolProvider
    provider: MarketDataProvider
    publisher: QuotePublisher
    logger: logging.Logger

    def execute(self) -> int:
        requested_symbols = self.symbols.list_symbols()
        if not requested_symbols:
            self.logger.warning("No symbols configured for quote collection.")
            return 0

        batch = self.provider.fetch_quotes(requested_symbols)
        if not batch.quotes:
            self.logger.warning("Provider returned no quotes for %s.", requested_symbols)
            return 0

        self.logger.info(
            "Collected %s quotes for %s symbols.",
            len(batch.quotes),
            len(requested_symbols),
        )
        self.publisher.publish(batch.quotes)
        return len(batch.quotes)
