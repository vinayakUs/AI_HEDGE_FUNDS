from __future__ import annotations

import json
import logging
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)

_NSE_INDICES = [
    "NIFTY 50",
    "NIFTY NEXT 50",
    "NIFTY MIDCAP 50",
    "NIFTY MIDCAP 100",
    "NIFTY SMALLCAP 100",
    "SECURITIES IN F&O",
]

_NSE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
}


def _parse_instruments_json(path: Path) -> list[dict[str, str]]:
    with open(path) as f:
        instruments = json.load(f)
    symbols = []
    for inst in instruments:
        if inst.get("exchange") == "NSE" and inst.get("asset_type") == "equity":
            symbols.append({
                "symbol": inst["symbol"],
                "name": inst["name"],
                "sector": "",
            })
    return symbols


async def _fetch_index_symbols(client: httpx.AsyncClient, index: str) -> list[dict[str, str]]:
    url = f"https://www.nseindia.com/api/equity-stockIndices?index={index.replace(' ', '%20')}"
    resp = await client.get(url)
    if resp.status_code != 200:
        logger.warning("NSE index %s returned %d", index, resp.status_code)
        return []

    data = resp.json()
    results = []
    for stock in data.get("data", []):
        symbol = stock.get("symbol", "")
        if not symbol or symbol == index:
            continue
        meta = stock.get("meta", {})
        results.append({
            "symbol": f"{symbol}.NS",
            "name": meta.get("companyName", "") or symbol,
            "sector": meta.get("industry", ""),
        })
    return results



async def fetch_nse_symbols(indices: list[str] | None = None) -> list[dict[str, str]]:
    indices = indices or _NSE_INDICES
    all_symbols: dict[str, dict[str, str]] = {}

    async with httpx.AsyncClient(headers=_NSE_HEADERS, timeout=15, follow_redirects=True) as client:
        try:
            await client.get("https://www.nseindia.com")
        except Exception as exc:
            logger.warning("NSE session init failed: %s", exc)
            return []

        for index in indices:
            try:
                symbols = await _fetch_index_symbols(client, index)
                for s in symbols:
                    sym = s["symbol"]
                    if sym not in all_symbols:
                        all_symbols[sym] = s
                logger.info("Fetched %d symbols from %s", len(symbols), index)
            except Exception as exc:
                logger.warning("NSE fetch %s failed: %s", index, exc)

        symbol_list = list(all_symbols.values())

    return symbol_list


async def load_symbols(
    instruments_path: str = "data/instruments.json",
    use_cache: bool = True,
) -> list[dict[str, str]]:
    cache = Path(instruments_path).parent / "symbols_cache.json"

    if use_cache and cache.exists():
        try:
            with open(cache) as f:
                cached = json.load(f)
            if cached:
                logger.info("Loaded %d symbols from cache", len(cached))
                return cached
        except Exception as exc:
            logger.warning("Cache read failed: %s", exc)

    logger.info("Fetching symbols from NSE API...")
    symbols = await fetch_nse_symbols()

    if not symbols:
        logger.info("NSE API empty, falling back to instruments.json")
        try:
            symbols = _parse_instruments_json(Path(instruments_path))
        except Exception as exc:
            logger.error("Failed to load instruments.json: %s", exc)
            return []

    if symbols:
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            with open(cache, "w") as f:
                json.dump(symbols, f, indent=2)
            logger.info("Cached %d symbols to %s", len(symbols), cache)
        except Exception as exc:
            logger.warning("Cache write failed: %s", exc)

    return symbols
