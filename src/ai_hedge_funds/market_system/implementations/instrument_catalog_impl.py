from __future__ import annotations

import json
from pathlib import Path

from ai_hedge_funds.market_system.domain.entities import Instrument


def load_instrument_catalog(path: Path) -> list[Instrument]:
    if not path.exists():
        return []

    raw_items = json.loads(path.read_text(encoding="utf-8"))
    instruments: list[Instrument] = []
    for item in raw_items:
        instruments.append(
            Instrument(
                instrument_id=_optional_int(item.get("instrument_id")),
                symbol=str(item["symbol"]).strip().upper(),
                name=_optional_str(item.get("name")),
                asset_type=_optional_str(item.get("asset_type")),
                scope=_optional_str(item.get("scope")),
                exchange=_optional_str(item.get("exchange")),
                base_currency=_optional_str(item.get("base_currency")),
                country=_optional_str(item.get("country")),
            )
        )
    return instruments


def index_instruments_by_symbol(instruments: list[Instrument]) -> dict[str, Instrument]:
    return {instrument.symbol: instrument for instrument in instruments}


def _optional_int(value: object) -> int | None:
    return None if value is None else int(str(value))


def _optional_str(value: object) -> str | None:
    return None if value is None else str(value)
