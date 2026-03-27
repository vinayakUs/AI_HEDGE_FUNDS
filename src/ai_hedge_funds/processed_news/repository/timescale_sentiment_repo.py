from __future__ import annotations

from datetime import datetime
from typing import Any

from psycopg import Connection, connect
from psycopg.sql import Identifier, Literal, SQL


class TimescaleSentimentRepository:
    def __init__(
        self,
        host: str,
        port: int,
        database: str,
        user: str,
        password: str,
        table_name: str,
    ) -> None:
        self.table_name = table_name
        self._connection: Connection[Any] = connect(
            host=host,
            port=port,
            dbname=database,
            user=user,
            password=password,
            autocommit=False,
        )

    def ensure_schema(self) -> None:
        table = Identifier(self.table_name)
        pk = Identifier(f"{self.table_name}_pkey")
        symbols_idx = Identifier(f"{self.table_name}_symbols_ts_idx")
        label_idx = Identifier(f"{self.table_name}_label_ts_idx")

        with self._connection.cursor() as cursor:
            cursor.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")
            cursor.execute(
                SQL(
                    """
                CREATE TABLE IF NOT EXISTS {table} (
                    id TEXT NOT NULL,
                    source TEXT NOT NULL,
                    headline TEXT NOT NULL,
                    url TEXT NOT NULL,
                    url_hash TEXT NOT NULL,
                    published_at TIMESTAMPTZ NOT NULL,
                    collected_at TIMESTAMPTZ NOT NULL,
                    processed_at TIMESTAMPTZ NOT NULL,
                    language TEXT NOT NULL DEFAULT 'en',
                    symbols TEXT[] NULL,
                    sectors TEXT[] NULL,
                    sentiment_label TEXT NOT NULL DEFAULT 'neutral',
                    sentiment_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                    sentiment_confidence DOUBLE PRECISION NOT NULL DEFAULT 0.0,
                    sentiment_method TEXT NOT NULL DEFAULT 'unknown',
                    PRIMARY KEY (id, published_at)
                )
                """
                ).format(table=table)
            )
            cursor.execute(
                SQL(
                    """
                SELECT create_hypertable(
                    {table_literal},
                    'published_at',
                    if_not_exists => TRUE
                )
                """
                ).format(table_literal=Literal(self.table_name))
            )
            cursor.execute(
                SQL(
                    """
                CREATE INDEX IF NOT EXISTS {symbols_idx}
                ON {table} (symbols, published_at DESC)
                """
                ).format(symbols_idx=symbols_idx, table=table)
            )
            cursor.execute(
                SQL(
                    """
                CREATE INDEX IF NOT EXISTS {label_idx}
                ON {table} (sentiment_label, published_at DESC)
                """
                ).format(label_idx=label_idx, table=table)
            )
        self._connection.commit()

    def save_event(
        self,
        *,
        event_id: str,
        source: str,
        headline: str,
        url: str,
        url_hash: str,
        published_at: datetime,
        collected_at: datetime,
        processed_at: datetime,
        language: str,
        symbols: list[str],
        sectors: list[str],
        sentiment_label: str,
        sentiment_score: float,
        sentiment_confidence: float,
        sentiment_method: str,
    ) -> None:
        with self._connection.cursor() as cursor:
            cursor.execute(
                SQL(
                    """
                INSERT INTO {table} (
                    id, source, headline, url, url_hash,
                    published_at, collected_at, processed_at, language,
                    symbols, sectors,
                    sentiment_label, sentiment_score, sentiment_confidence, sentiment_method
                ) VALUES (
                    %(id)s, %(source)s, %(headline)s, %(url)s, %(url_hash)s,
                    %(published_at)s, %(collected_at)s, %(processed_at)s, %(language)s,
                    %(symbols)s, %(sectors)s,
                    %(sentiment_label)s, %(sentiment_score)s, %(sentiment_confidence)s,
                    %(sentiment_method)s
                )
                ON CONFLICT (id, published_at) DO UPDATE SET
                    source = EXCLUDED.source,
                    headline = EXCLUDED.headline,
                    url = EXCLUDED.url,
                    url_hash = EXCLUDED.url_hash,
                    published_at = EXCLUDED.published_at,
                    collected_at = EXCLUDED.collected_at,
                    processed_at = EXCLUDED.processed_at,
                    language = EXCLUDED.language,
                    symbols = EXCLUDED.symbols,
                    sectors = EXCLUDED.sectors,
                    sentiment_label = EXCLUDED.sentiment_label,
                    sentiment_score = EXCLUDED.sentiment_score,
                    sentiment_confidence = EXCLUDED.sentiment_confidence,
                    sentiment_method = EXCLUDED.sentiment_method
                """
                ).format(table=Identifier(self.table_name)),
                {
                    "id": event_id,
                    "source": source,
                    "headline": headline,
                    "url": url,
                    "url_hash": url_hash,
                    "published_at": published_at,
                    "collected_at": collected_at,
                    "processed_at": processed_at,
                    "language": language,
                    "symbols": symbols or [],
                    "sectors": sectors or [],
                    "sentiment_label": sentiment_label,
                    "sentiment_score": sentiment_score,
                    "sentiment_confidence": sentiment_confidence,
                    "sentiment_method": sentiment_method,
                },
            )
        self._connection.commit()

    def query_events(
        self,
        *,
        symbol: str | None = None,
        sentiment_label: str | None = None,
        from_ts: datetime | None = None,
        to_ts: datetime | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        conditions: list[SQL] = []
        params: dict[str, Any] = {"limit": limit}

        if symbol:
            conditions.append(SQL("%(symbol)s = ANY(symbols)"))
            params["symbol"] = symbol
        if sentiment_label:
            conditions.append(SQL("sentiment_label = %(sentiment_label)s"))
            params["sentiment_label"] = sentiment_label
        if from_ts:
            conditions.append(SQL("published_at >= %(from_ts)s"))
            params["from_ts"] = from_ts
        if to_ts:
            conditions.append(SQL("published_at <= %(to_ts)s"))
            params["to_ts"] = to_ts

        where = SQL(" WHERE ") + SQL(" AND ").join(conditions) if conditions else SQL("")

        query = SQL(
            """
            SELECT id, source, headline, url, url_hash,
                   published_at, collected_at, processed_at, language,
                   symbols, sectors,
                   sentiment_label, sentiment_score, sentiment_confidence, sentiment_method
            FROM {table}
            {where}
            ORDER BY published_at DESC
            LIMIT %(limit)s
            """
        ).format(
            table=Identifier(self.table_name),
            where=where,
        )

        with self._connection.cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()

        return [_row_to_dict(row) for row in rows]

    def query_aggregate(
        self,
        *,
        symbol: str | None = None,
        from_ts: datetime | None = None,
        to_ts: datetime | None = None,
        bucket: str = "1 hour",
    ) -> list[dict[str, Any]]:
        conditions: list[SQL] = []
        params: dict[str, Any] = {"bucket": bucket}

        if symbol:
            conditions.append(SQL("%(symbol)s = ANY(symbols)"))
            params["symbol"] = symbol
        if from_ts:
            conditions.append(SQL("published_at >= %(from_ts)s"))
            params["from_ts"] = from_ts
        if to_ts:
            conditions.append(SQL("published_at <= %(to_ts)s"))
            params["to_ts"] = to_ts

        where = SQL(" WHERE ") + SQL(" AND ").join(conditions) if conditions else SQL("")

        query = SQL(
            """
            SELECT
                %(symbol_label)s AS symbol,
                time_bucket(%(bucket)s::interval, published_at) AS bucket,
                AVG(sentiment_score) AS avg_score,
                COUNT(*) AS count,
                COUNT(*) FILTER (WHERE sentiment_label = 'positive') AS positive,
                COUNT(*) FILTER (WHERE sentiment_label = 'negative') AS negative,
                COUNT(*) FILTER (WHERE sentiment_label = 'neutral') AS neutral
            FROM {table}
            {where}
            GROUP BY bucket
            ORDER BY bucket DESC
            LIMIT 168
            """
        ).format(
            table=Identifier(self.table_name),
            where=where,
        )

        params["symbol_label"] = symbol or "*"

        with self._connection.cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()

        return [
            {
                "symbol": str(row[0]),
                "bucket": row[1].isoformat() if row[1] else None,
                "avg_score": round(float(row[2]), 4) if row[2] is not None else 0.0,
                "count": int(row[3]),
                "positive": int(row[4]),
                "negative": int(row[5]),
                "neutral": int(row[6]),
            }
            for row in rows
        ]

    def query_symbol_summary(
        self,
        *,
        symbol: str,
        hours: int = 24,
    ) -> dict[str, Any]:
        query = SQL(
            """
            SELECT
                COUNT(*) AS total,
                COUNT(*) FILTER (WHERE sentiment_label = 'positive') AS positive,
                COUNT(*) FILTER (WHERE sentiment_label = 'negative') AS negative,
                COUNT(*) FILTER (WHERE sentiment_label = 'neutral') AS neutral,
                AVG(sentiment_score) AS avg_score
            FROM {table}
            WHERE %(symbol)s = ANY(symbols)
                AND published_at >= NOW() - %(hours)s * INTERVAL '1 hour'
            """
        ).format(table=Identifier(self.table_name))

        latest_query = SQL(
            """
            SELECT headline, sentiment_score
            FROM {table}
            WHERE %(symbol)s = ANY(symbols)
            ORDER BY published_at DESC
            LIMIT 1
            """
        ).format(table=Identifier(self.table_name))

        with self._connection.cursor() as cursor:
            cursor.execute(query, {"symbol": symbol, "hours": hours})
            row = cursor.fetchone()

            cursor.execute(latest_query, {"symbol": symbol})
            latest = cursor.fetchone()

        return {
            "symbol": symbol,
            "avg_score": round(float(row[4]), 4) if row[4] is not None else 0.0,
            "news_count": int(row[0]),
            "positive": int(row[1]),
            "negative": int(row[2]),
            "neutral": int(row[3]),
            "latest_headline": str(latest[0]) if latest else None,
            "latest_score": round(float(latest[1]), 4) if latest else None,
        }

    def close(self) -> None:
        self._connection.close()


def _row_to_dict(row: tuple) -> dict[str, Any]:
    return {
        "id": str(row[0]),
        "source": str(row[1]),
        "headline": str(row[2]),
        "url": str(row[3]),
        "url_hash": str(row[4]),
        "published_at": row[5].isoformat() if row[5] else None,
        "collected_at": row[6].isoformat() if row[6] else None,
        "processed_at": row[7].isoformat() if row[7] else None,
        "language": str(row[8]),
        "symbols": list(row[9]) if row[9] else [],
        "sectors": list(row[10]) if row[10] else [],
        "sentiment": {
            "label": str(row[11]),
            "score": round(float(row[12]), 4),
            "confidence": round(float(row[13]), 4),
            "method": str(row[14]),
        },
    }
