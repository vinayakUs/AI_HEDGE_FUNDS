#!/usr/bin/env python3
"""Backfill historical OHLCV data from Yahoo Finance into TimescaleDB.

Usage:
    python scripts/backfill_historical.py [--symbols TCS.NS RELIANCE.NS] [--period 1mo] [--interval 1m]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import UTC
from pathlib import Path

import yfinance as yf
from psycopg import connect

# Add src to path so we can import project config
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from ai_hedge_funds.config import Settings


def load_symbols(path: Path) -> list[dict]:
    if not path.exists():
        print(f"Error: instruments file not found: {path}")
        sys.exit(1)
    return json.loads(path.read_text(encoding="utf-8"))


def backfill(
    symbols: list[str],
    symbol_instrument_ids: dict[str, int | None],
    settings: Settings,
    period: str,
    interval: str,
) -> None:
    print(f"Connecting to TimescaleDB at {settings.timescale_host}:{settings.timescale_port}")
    conn = connect(
        host=settings.timescale_host,
        port=settings.timescale_port,
        dbname=settings.timescale_database,
        user=settings.timescale_user,
        password=settings.timescale_password,
        connect_timeout=5,
    )

    total_rows = 0
    for i, symbol in enumerate(symbols):
        print(f"\n[{i + 1}/{len(symbols)}] Fetching {symbol} (period={period}, interval={interval})...")

        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period=period, interval=interval)
        except Exception as exc:
            print(f"  ERROR fetching {symbol}: {exc}")
            continue

        if hist.empty:
            print(f"  No data returned for {symbol}, skipping.")
            continue

        print(f"  Got {len(hist)} rows")

        rows_to_insert = []
        for ts_idx, row in hist.iterrows():
            timestamp = ts_idx.to_pydatetime()
            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=UTC)
            else:
                timestamp = timestamp.astimezone(UTC)

            close_val = row.get("Close")
            if close_val is None or str(close_val) == "nan":
                continue

            open_val = row.get("Open")
            high_val = row.get("High")
            low_val = row.get("Low")
            vol_val = row.get("Volume")

            rows_to_insert.append({
                "instrument_id": symbol_instrument_ids.get(symbol),
                "symbol": symbol,
                "ts": timestamp,
                "price": float(close_val),
                "open": float(open_val) if open_val is not None and str(open_val) != "nan" else None,
                "high": float(high_val) if high_val is not None and str(high_val) != "nan" else None,
                "low": float(low_val) if low_val is not None and str(low_val) != "nan" else None,
                "close": float(close_val),
                "volume": int(vol_val) if vol_val is not None and str(vol_val) != "nan" else None,
                "interval": interval,
                "source": "yahoo_finance_backfill",
            })

        if not rows_to_insert:
            print(f"  No valid rows for {symbol}, skipping.")
            continue

        inserted = 0
        batch_size = 500
        with conn.cursor() as cursor:
            for batch_start in range(0, len(rows_to_insert), batch_size):
                batch = rows_to_insert[batch_start : batch_start + batch_size]
                cursor.executemany(
                    """
                    INSERT INTO {table} (
                        instrument_id, symbol, ts, price, open, high, low, close, volume, interval, source
                    ) VALUES (
                        %(instrument_id)s, %(symbol)s, %(ts)s, %(price)s, %(open)s,
                        %(high)s, %(low)s, %(close)s, %(volume)s, %(interval)s, %(source)s
                    )
                    ON CONFLICT (symbol, ts, interval) DO UPDATE SET
                        instrument_id = EXCLUDED.instrument_id,
                        price = EXCLUDED.price,
                        open = EXCLUDED.open,
                        high = EXCLUDED.high,
                        low = EXCLUDED.low,
                        close = EXCLUDED.close,
                        volume = EXCLUDED.volume,
                        source = EXCLUDED.source
                    """.format(table=settings.timescale_quotes_table),
                    batch,
                )
                inserted += len(batch)

        conn.commit()
        total_rows += inserted
        print(f"  Inserted {inserted} rows for {symbol}")

        if i < len(symbols) - 1:
            time.sleep(1)

    conn.close()
    print(f"\nDone. Total rows inserted: {total_rows}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Backfill historical market data")
    parser.add_argument(
        "--symbols",
        nargs="*",
        default=None,
        help="Specific symbols to backfill (default: all from instruments.json)",
    )
    parser.add_argument("--period", default="1mo", help="yfinance period (default: 1mo)")
    parser.add_argument("--interval", default="1m", help="yfinance interval (default: 1m)")
    args = parser.parse_args()

    settings = Settings.from_env()
    instruments = load_symbols(settings.instrument_catalog_path)

    symbol_instrument_ids: dict[str, int | None] = {
        inst["symbol"]: inst.get("instrument_id") for inst in instruments
    }

    if args.symbols:
        symbols = [s for s in args.symbols if s in symbol_instrument_ids]
        if not symbols:
            print("Error: none of the specified symbols found in instruments.json")
            sys.exit(1)
    else:
        symbols = list(symbol_instrument_ids.keys())

    print(f"Backfilling {len(symbols)} symbols")
    print(f"Period: {args.period}, Interval: {args.interval}")
    print(f"DB: {settings.timescale_host}:{settings.timescale_port}/{settings.timescale_database}")
    print()

    backfill(symbols, symbol_instrument_ids, settings, args.period, args.interval)


if __name__ == "__main__":
    main()
