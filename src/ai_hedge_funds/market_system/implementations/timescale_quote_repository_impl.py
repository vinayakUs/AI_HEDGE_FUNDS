from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from psycopg import Connection, connect
from psycopg.sql import Identifier, Literal, SQL

from ai_hedge_funds.market_system.domain.entities import StockQuote


@dataclass(frozen=True, slots=True)
class ConsumedQuote:
    quote: StockQuote
    topic: str
    partition: int
    offset: int


class TimescaleQuoteRepository:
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
        table_name = Identifier(self.table_name)
        quote_constraint = Identifier(f"{self.table_name}_symbol_ts_interval_key")
        symbol_index = Identifier(f"{self.table_name}_symbol_ts_idx")
        with self._connection.cursor() as cursor:
            cursor.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")
            cursor.execute(
                SQL(
                    """
                CREATE TABLE IF NOT EXISTS {table_name} (
                    instrument_id BIGINT NULL,
                    symbol TEXT NOT NULL,
                    ts TIMESTAMPTZ NOT NULL,
                    price DOUBLE PRECISION NULL,
                    open DOUBLE PRECISION NULL,
                    high DOUBLE PRECISION NULL,
                    low DOUBLE PRECISION NULL,
                    close DOUBLE PRECISION NULL,
                    volume BIGINT NULL,
                    interval TEXT NOT NULL,
                    source TEXT NOT NULL,
                    CONSTRAINT {quote_constraint}
                        UNIQUE (symbol, ts, interval)
                )
                """
                ).format(
                    table_name=table_name,
                    quote_constraint=quote_constraint,
                )
            )
            cursor.execute(
                SQL(
                    """
                    ALTER TABLE {table_name}
                    ADD COLUMN IF NOT EXISTS instrument_id BIGINT NULL
                    """
                ).format(table_name=table_name)
            )
            cursor.execute(
                SQL(
                    """
                SELECT create_hypertable(
                    {table_name},
                    'ts',
                    if_not_exists => TRUE
                )
                """
                ).format(table_name=Literal(self.table_name))
            )
            cursor.execute(
                SQL(
                    """
                    CREATE INDEX IF NOT EXISTS {symbol_index}
                    ON {table_name} (symbol, ts DESC)
                    """
                ).format(symbol_index=symbol_index, table_name=table_name)
            )
        self._connection.commit()

    def save_consumed_quote(
        self,
        consumed_quote: ConsumedQuote,
        instrument_id: int | None = None,
    ) -> None:
        quote = consumed_quote.quote
        with self._connection.cursor() as cursor:
            cursor.execute(
                SQL(
                    """
                INSERT INTO {table_name} (
                    instrument_id,
                    symbol,
                    ts,
                    price,
                    open,
                    high,
                    low,
                    close,
                    volume,
                    interval,
                    source
                ) VALUES (
                    %(instrument_id)s,
                    %(symbol)s,
                    %(ts)s,
                    %(price)s,
                    %(open)s,
                    %(high)s,
                    %(low)s,
                    %(close)s,
                    %(volume)s,
                    %(interval)s,
                    %(source)s
                )
                ON CONFLICT (symbol, ts, interval) DO UPDATE
                SET
                    instrument_id = EXCLUDED.instrument_id,
                    price = EXCLUDED.price,
                    open = EXCLUDED.open,
                    high = EXCLUDED.high,
                    low = EXCLUDED.low,
                    close = EXCLUDED.close,
                    volume = EXCLUDED.volume,
                    source = EXCLUDED.source
                """
                ).format(table_name=Identifier(self.table_name)),
                {
                    "instrument_id": instrument_id,
                    "symbol": quote.symbol,
                    "ts": quote.timestamp,
                    "price": quote.price,
                    "open": quote.open_price,
                    "high": quote.high_price,
                    "low": quote.low_price,
                    "close": quote.price,
                    "volume": quote.volume,
                    "interval": "1m",
                    "source": quote.source,
                },
            )
        self._connection.commit()

    def backfill_instrument_ids(
        self,
        instruments_table_name: str,
    ) -> None:
        with self._connection.cursor() as cursor:
            cursor.execute(
                SQL(
                    """
                    UPDATE {quotes_table} AS q
                    SET instrument_id = i.instrument_id
                    FROM {instruments_table} AS i
                    WHERE q.symbol = i.symbol
                    AND (
                        q.instrument_id IS DISTINCT FROM i.instrument_id
                    )
                    """
                ).format(
                    quotes_table=Identifier(self.table_name),
                    instruments_table=Identifier(instruments_table_name),
                )
            )
        self._connection.commit()

    def close(self) -> None:
        self._connection.close()


def fetch_latest_candle(
    host: str,
    port: int,
    database: str,
    user: str,
    password: str,
    table_name: str,
    symbol: str,
) -> dict[str, Any] | None:
    table = Identifier(table_name)
    with connect(
        host=host,
        port=port,
        dbname=database,
        user=user,
        password=password,
        connect_timeout=2,
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                SQL(
                    """
                    SELECT ts, open, high, low, close, volume
                    FROM {table}
                    WHERE symbol = %s
                        AND open IS NOT NULL
                        AND high IS NOT NULL
                        AND low IS NOT NULL
                        AND close IS NOT NULL
                    ORDER BY ts DESC
                    LIMIT 1
                    """
                ).format(table=table),
                [symbol],
            )
            row = cursor.fetchone()

    if not row or row[0] is None:
        return None

    from datetime import UTC

    return {
        "ts": row[0].astimezone(UTC).isoformat(),
        "open": float(row[1]),
        "high": float(row[2]),
        "low": float(row[3]),
        "close": float(row[4]),
        "value": float(row[4]),
        "volume": int(row[5]) if row[5] is not None else 0,
    }
