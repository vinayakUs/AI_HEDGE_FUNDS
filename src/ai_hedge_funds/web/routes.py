from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from flask import Blueprint, Response, current_app, jsonify, request, stream_with_context
from psycopg import connect
from psycopg.sql import Identifier, Placeholder, SQL

from ai_hedge_funds.config import Settings

web_bp = Blueprint("web", __name__)


@web_bp.get("/")
def index():
    return jsonify(
        {
            "message": "AI Hedge Funds backend is running.",
            "app_name": current_app.config["APP_NAME"],
            "environment": current_app.config["ENVIRONMENT"],
            "data_dir": current_app.config["DATA_DIR"],
            "frontend": "Run the Angular UI from the frontend/ directory.",
        }
    )


@web_bp.get("/health")
def health():
    return jsonify(
        {
            "status": "ok",
            "app_name": current_app.config["APP_NAME"],
            "environment": current_app.config["ENVIRONMENT"],
        }
    )


@web_bp.get("/stream/candle")
def stream_candle():
    symbol = request.args.get("symbol", "").strip()
    if not symbol:
        return jsonify({"error": "Missing required query parameter: symbol"}), 400

    settings = Settings.from_env()

    from ai_hedge_funds.market_system.implementations.timescale_quote_repository_impl import (
        fetch_latest_candle,
    )

    def generate():
        last_ts = None
        while True:
            candle = fetch_latest_candle(
                host=settings.timescale_host,
                port=settings.timescale_port,
                database=settings.timescale_database,
                user=settings.timescale_user,
                password=settings.timescale_password,
                table_name=settings.timescale_quotes_table,
                symbol=symbol,
            )
            if candle and candle["ts"] != last_ts:
                last_ts = candle["ts"]
                yield f"data: {json.dumps(candle)}\n\n"

            time.sleep(5)

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@web_bp.get("/trades/country")
def country_trade_series():
    country_name = (request.args.get("name") or "").strip()
    symbol_name = (request.args.get("symbol") or "").strip()
    if not country_name:
        return jsonify({"error": "Missing required query parameter: name"}), 400

    settings = Settings.from_env()
    instruments = _load_instruments(settings.instrument_catalog_path)
    canonical_country = _canonical_country(country_name)

    matched_instruments = [
        instrument
        for instrument in instruments
        if _canonical_country(str(instrument.get("country", ""))) == canonical_country
    ]

    symbols = [str(instrument.get("symbol", "")).strip() for instrument in matched_instruments]
    symbols = [symbol for symbol in symbols if symbol]

    if not symbols:
        return jsonify(
            {
                "country": country_name,
                "matched_country": canonical_country or country_name,
                "symbols": [],
                "series": [],
                "selected_symbol": "",
                "cards": [],
                "source": "none",
            }
        )

    selected_symbol = symbol_name or symbols[0]
    if selected_symbol not in symbols:
        return jsonify({"error": "Symbol is not valid for the selected country"}), 400

    series = _fetch_series_from_timescale(settings, [selected_symbol], limit=240)
    cards = _fetch_symbol_cards_from_timescale(settings, symbols)
    source = "timescale" if series else "none"

    symbol_names = {
        str(inst.get("symbol", "")).strip(): str(inst.get("name", "")).strip()
        for inst in matched_instruments
    }
    for card in cards:
        card["name"] = symbol_names.get(card.get("symbol", ""), "")

    return jsonify(
        {
            "country": country_name,
            "matched_country": canonical_country or country_name,
            "symbols": symbols,
            "series": series,
            "selected_symbol": selected_symbol,
            "cards": cards,
            "source": source,
        }
    )


def _load_instruments(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []

    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]

    return []


def _canonical_country(country_name: str) -> str:
    normalized = " ".join(country_name.strip().lower().split())
    aliases = {
        "united states of america": "united states",
        "usa": "united states",
        "uk": "united kingdom",
        "russian federation": "russia",
        "czechia": "czech republic",
        "ivory coast": "cote d'ivoire",
        "viet nam": "vietnam",
        "south korea": "korea, republic of",
        "north korea": "korea, democratic people's republic of",
        "lao pdr": "laos",
        "united republic of tanzania": "tanzania",
        "syrian arab republic": "syria",
    }
    return aliases.get(normalized, normalized)


def _fetch_series_from_timescale(
    settings: Settings,
    symbols: list[str],
    limit: int = 240,
) -> list[dict[str, Any]]:
    symbol_placeholders = SQL(", ").join(Placeholder() for _ in symbols)
    query = SQL(
        """
        SELECT
            ts,
            AVG(open) AS avg_open,
            AVG(high) AS avg_high,
            AVG(low) AS avg_low,
            AVG(close) AS avg_close,
            SUM(volume) AS total_volume
        FROM {quotes_table}
        WHERE symbol IN ({symbol_list})
            AND open IS NOT NULL
            AND high IS NOT NULL
            AND low IS NOT NULL
            AND close IS NOT NULL
        GROUP BY ts
        ORDER BY ts DESC
        LIMIT {row_limit}
        """
    ).format(
        quotes_table=Identifier(settings.timescale_quotes_table),
        symbol_list=symbol_placeholders,
        row_limit=Placeholder(),
    )

    try:
        with connect(
            host=settings.timescale_host,
            port=settings.timescale_port,
            dbname=settings.timescale_database,
            user=settings.timescale_user,
            password=settings.timescale_password,
            connect_timeout=2,
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute(query, [*symbols, limit])
                rows = cursor.fetchall()
    except Exception:
        return []

    series = [
        {
            "ts": row[0].astimezone(UTC).isoformat(),
            "open": float(row[1]),
            "high": float(row[2]),
            "low": float(row[3]),
            "close": float(row[4]),
            "value": float(row[4]),
            "volume": int(row[5]) if row[5] is not None else 0,
        }
        for row in reversed(rows)
        if row[0] is not None
        and row[1] is not None
        and row[2] is not None
        and row[3] is not None
        and row[4] is not None
    ]
    return series


def _fetch_symbol_cards_from_timescale(
    settings: Settings,
    symbols: list[str],
) -> list[dict[str, Any]]:
    symbol_placeholders = SQL(", ").join(Placeholder() for _ in symbols)
    query = SQL(
        """
        WITH ranked AS (
            SELECT
                symbol,
                ts,
                COALESCE(close, price) AS value,
                ROW_NUMBER() OVER (
                    PARTITION BY symbol
                    ORDER BY ts DESC
                ) AS rn
            FROM {quotes_table}
            WHERE symbol IN ({symbol_list})
                AND COALESCE(close, price) IS NOT NULL
        )
        SELECT
            symbol,
            MAX(CASE WHEN rn = 1 THEN value END) AS latest,
            MAX(CASE WHEN rn = 2 THEN value END) AS previous
        FROM ranked
        WHERE rn <= 2
        GROUP BY symbol
        """
    ).format(
        quotes_table=Identifier(settings.timescale_quotes_table),
        symbol_list=symbol_placeholders,
    )

    try:
        with connect(
            host=settings.timescale_host,
            port=settings.timescale_port,
            dbname=settings.timescale_database,
            user=settings.timescale_user,
            password=settings.timescale_password,
            connect_timeout=2,
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute(query, [*symbols])
                rows = cursor.fetchall()
    except Exception:
        rows = []

    stats_by_symbol: dict[str, tuple[float | None, float | None]] = {
        str(row[0]): (
            float(row[1]) if row[1] is not None else None,
            float(row[2]) if row[2] is not None else None,
        )
        for row in rows
    }

    cards: list[dict[str, Any]] = []
    for symbol in symbols:
        latest, previous = stats_by_symbol.get(symbol, (None, None))
        change_pct = None
        if latest is not None and previous not in (None, 0):
            change_pct = ((latest - previous) / previous) * 100

        cards.append(
            {
                "symbol": symbol,
                "price": latest,
                "change_pct": change_pct,
            }
        )

    return cards


def _get_sentiment_repo() -> Any:
    from ai_hedge_funds.processed_news.repository.timescale_sentiment_repo import (
        TimescaleSentimentRepository,
    )

    settings = Settings.from_env()
    return TimescaleSentimentRepository(
        host=settings.timescale_host,
        port=settings.timescale_port,
        database=settings.timescale_database,
        user=settings.timescale_user,
        password=settings.timescale_password,
        table_name=settings.timescale_sentiment_table,
    )


def _parse_optional_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value)


@web_bp.get("/sentiment")
def sentiment_events():
    symbol = request.args.get("symbol", "").strip() or None
    label = request.args.get("label", "").strip() or None
    from_ts = _parse_optional_datetime(request.args.get("from"))
    to_ts = _parse_optional_datetime(request.args.get("to"))
    limit = int(request.args.get("limit", "100"))

    try:
        repo = _get_sentiment_repo()
        results = repo.query_events(
            symbol=symbol,
            sentiment_label=label,
            from_ts=from_ts,
            to_ts=to_ts,
            limit=limit,
        )
        repo.close()
    except Exception:
        return jsonify([])

    return jsonify(results)


@web_bp.get("/sentiment/aggregate")
def sentiment_aggregate():
    symbol = request.args.get("symbol", "").strip() or None
    from_ts = _parse_optional_datetime(request.args.get("from"))
    to_ts = _parse_optional_datetime(request.args.get("to"))
    bucket = request.args.get("bucket", "1 hour").strip() or "1 hour"

    try:
        repo = _get_sentiment_repo()
        results = repo.query_aggregate(
            symbol=symbol,
            from_ts=from_ts,
            to_ts=to_ts,
            bucket=bucket,
        )
        repo.close()
    except Exception:
        return jsonify([])

    return jsonify(results)


@web_bp.get("/sentiment/symbols")
def sentiment_symbol_summary():
    symbol = request.args.get("symbol", "").strip()
    if not symbol:
        return jsonify({"error": "Missing required query parameter: symbol"}), 400
    hours = int(request.args.get("hours", "24"))

    try:
        repo = _get_sentiment_repo()
        result = repo.query_symbol_summary(symbol=symbol, hours=hours)
        repo.close()
    except Exception:
        return jsonify({"symbol": symbol, "error": "No data"})

    return jsonify(result)
