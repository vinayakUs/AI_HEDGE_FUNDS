from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
import logging

import yfinance as yf

from ai_hedge_funds.market_system.abstractions.interfaces import CollectionBatch, MarketDataProvider
from ai_hedge_funds.market_system.domain.entities import StockQuote


@dataclass(slots=True)
class YahooFinanceProvider(MarketDataProvider):
    max_workers: int = 4
    logger: logging.Logger | None = None

    def fetch_quotes(self, symbols: list[str]) -> CollectionBatch:
        if not symbols:
            return CollectionBatch(quotes=[])

        worker_count = min(len(symbols), self.max_workers)
        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            normalized_candidates = list(executor.map(self._fetch_and_normalize, symbols))

        normalized_quotes = [quote for quote in normalized_candidates if quote is not None]

        return CollectionBatch(quotes=normalized_quotes)

    def _fetch_and_normalize(self, symbol: str) -> StockQuote | None:
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period="1d", interval="1m")
            if hist.empty:
                self._log_warning(
                    "Skipping symbol %s because yfinance returned no data.",
                    symbol,
                )
                return None

            row = hist.iloc[-1]
            timestamp = hist.index[-1].to_pydatetime()
            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=UTC)
            else:
                timestamp = timestamp.astimezone(UTC)

            price = row.get("Close")
            if price is None:
                self._log_warning(
                    "Skipping symbol %s because close price is None.",
                    symbol,
                )
                return None

            currency = _safe_str(ticker.fast_info.get("currency"))

            return StockQuote(
                symbol=symbol.upper(),
                price=float(price),
                open_price=_safe_float(row.get("Open")),
                high_price=_safe_float(row.get("High")),
                low_price=_safe_float(row.get("Low")),
                volume=_safe_int(row.get("Volume")),
                timestamp=timestamp,
                source="yahoo_finance",
                currency=currency,
                market_state=None,
            )
        except Exception as exc:
            self._log_warning("Skipping symbol %s because quote fetch failed: %s", symbol, exc)
            return None

    def _log_warning(self, message: str, *args: object) -> None:
        if self.logger is not None:
            self.logger.warning(message, *args)


def _safe_float(value: object) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_int(value: object) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _safe_str(value: object) -> str | None:
    if value is None:
        return None
    return str(value)
