from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
import json
import logging
from typing import SupportsFloat, SupportsInt
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ai_hedge_funds.market_system.abstractions.interfaces import CollectionBatch, MarketDataProvider
from ai_hedge_funds.market_system.domain.entities import StockQuote


@dataclass(slots=True)
class YahooFinanceProvider(MarketDataProvider):
    timeout_seconds: int = 15
    base_url: str = "https://query1.finance.yahoo.com/v8/finance/chart"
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
            payload = self._fetch_symbol_chart(symbol)
            normalized = self._normalize(payload)
        except RuntimeError as exc:
            self._log_warning("Skipping symbol %s because quote fetch failed: %s", symbol, exc)
            return None

        if normalized is None:
            self._log_warning(
                "Skipping symbol %s because Yahoo Finance returned incomplete quote data.",
                symbol,
            )
            return None

        return normalized

    def _fetch_symbol_chart(self, symbol: str) -> dict:
        request = Request(
            f"{self.base_url}/{symbol}?interval=1m&range=1d&includePrePost=true",
            headers={"User-Agent": "ai-hedge-funds-market-system/1.0"},
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise RuntimeError(f"Yahoo Finance rejected symbol {symbol}: HTTP {exc.code}") from exc
        except URLError as exc:
            raise RuntimeError(f"Yahoo Finance request failed for symbol {symbol}: {exc}") from exc

        result = payload.get("chart", {}).get("result", [])
        if not result:
            raise RuntimeError(f"Yahoo Finance returned no chart data for symbol {symbol}.")
        return result[0]

    def _normalize(self, payload: dict) -> StockQuote | None:
        meta = payload.get("meta", {})
        indicators = payload.get("indicators", {}).get("quote", [])
        if not indicators:
            return None

        quote_data = indicators[0]
        timestamps = payload.get("timestamp", [])
        closes = quote_data.get("close", [])
        if not timestamps or not closes:
            return None

        latest_index = self._find_latest_valid_index(closes)
        if latest_index is None:
            return None

        symbol = meta.get("symbol")
        timestamp = timestamps[latest_index]
        price = closes[latest_index]
        if symbol is None or price is None or timestamp is None:
            return None

        return StockQuote(
            symbol=str(symbol).upper(),
            price=float(price),
            open_price=_indexed_optional_float(quote_data.get("open"), latest_index),
            high_price=_indexed_optional_float(quote_data.get("high"), latest_index),
            low_price=_indexed_optional_float(quote_data.get("low"), latest_index),
            volume=_indexed_optional_int(quote_data.get("volume"), latest_index),
            timestamp=datetime.fromtimestamp(int(timestamp), tz=UTC),
            source="yahoo_finance",
            currency=_optional_str(meta.get("currency")),
            market_state=_optional_str(meta.get("marketState")),
        )

    def _find_latest_valid_index(self, closes: list[object]) -> int | None:
        for index in range(len(closes) - 1, -1, -1):
            if closes[index] is not None:
                return index
        return None

    def _log_warning(self, message: str, *args: object) -> None:
        if self.logger is not None:
            self.logger.warning(message, *args)


def _optional_float(value: SupportsFloat | str | None) -> float | None:
    return None if value is None else float(value)

def _optional_int(value: SupportsInt | str | None) -> int | None:
    return None if value is None else int(value)


def _optional_str(value: object) -> str | None:
    if value is None:
        return None
    return str(value)


def _indexed_optional_float(values: object, index: int) -> float | None:
    if not isinstance(values, list) or index >= len(values):
        return None
    return _optional_float(values[index])


def _indexed_optional_int(values: object, index: int) -> int | None:
    if not isinstance(values, list) or index >= len(values):
        return None
    return _optional_int(values[index])
