from __future__ import annotations

from typing import Any

from psycopg import Connection, connect
from psycopg.sql import Identifier, SQL

from ai_hedge_funds.market_system.domain.entities import Instrument


class InstrumentRepository:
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
        instruments_table = Identifier(self.table_name)
        with self._connection.cursor() as cursor:
            cursor.execute(
                SQL(
                    """
                    CREATE TABLE IF NOT EXISTS {instruments_table} (
                        instrument_id BIGINT NULL,
                        symbol TEXT PRIMARY KEY,
                        name TEXT NULL,
                        asset_type TEXT NULL,
                        scope TEXT NULL,
                        exchange TEXT NULL,
                        base_currency TEXT NULL,
                        country TEXT NULL
                    )
                    """
                ).format(instruments_table=instruments_table)
            )
            existing_columns = self._fetch_existing_columns(cursor)
            missing_columns = {
                "instrument_id": "BIGINT NULL",
                "scope": "TEXT NULL",
                "exchange": "TEXT NULL",
                "country": "TEXT NULL",
            }
            for column_name, column_type in missing_columns.items():
                if column_name in existing_columns:
                    continue
                cursor.execute(
                    SQL(
                        """
                        ALTER TABLE {instruments_table}
                        ADD COLUMN {column_name} {column_type}
                        """
                    ).format(
                        instruments_table=instruments_table,
                        column_name=Identifier(column_name),
                        column_type=SQL(column_type),
                    )
                )
        self._connection.commit()

    def upsert_instruments(self, instruments: list[Instrument]) -> None:
        if not instruments:
            return

        with self._connection.cursor() as cursor:
            for instrument in instruments:
                cursor.execute(
                    SQL(
                        """
                        INSERT INTO {instruments_table} (
                            instrument_id,
                            symbol,
                            name,
                            asset_type,
                            scope,
                            exchange,
                            base_currency,
                            country
                        )
                        VALUES (
                            %(instrument_id)s,
                            %(symbol)s,
                            %(name)s,
                            %(asset_type)s,
                            %(scope)s,
                            %(exchange)s,
                            %(base_currency)s,
                            %(country)s
                        )
                        ON CONFLICT (symbol) DO UPDATE
                        SET
                            instrument_id = EXCLUDED.instrument_id,
                            name = EXCLUDED.name,
                            asset_type = EXCLUDED.asset_type,
                            scope = EXCLUDED.scope,
                            exchange = EXCLUDED.exchange,
                            base_currency = EXCLUDED.base_currency,
                            country = EXCLUDED.country
                        """
                    ).format(instruments_table=Identifier(self.table_name)),
                    {
                        "instrument_id": instrument.instrument_id,
                        "symbol": instrument.symbol,
                        "name": instrument.name,
                        "asset_type": instrument.asset_type,
                        "scope": instrument.scope,
                        "exchange": instrument.exchange,
                        "base_currency": instrument.base_currency,
                        "country": instrument.country,
                    },
                )
        self._connection.commit()

    def sync_instruments(self, instruments: list[Instrument]) -> None:
        with self._connection.cursor() as cursor:
            if instruments:
                for instrument in instruments:
                    cursor.execute(
                        SQL(
                            """
                            INSERT INTO {instruments_table} (
                                instrument_id,
                                symbol,
                                name,
                                asset_type,
                                scope,
                                exchange,
                                base_currency,
                                country
                            )
                            VALUES (
                                %(instrument_id)s,
                                %(symbol)s,
                                %(name)s,
                                %(asset_type)s,
                                %(scope)s,
                                %(exchange)s,
                                %(base_currency)s,
                                %(country)s
                            )
                            ON CONFLICT (symbol) DO UPDATE
                            SET
                                instrument_id = EXCLUDED.instrument_id,
                                name = EXCLUDED.name,
                                asset_type = EXCLUDED.asset_type,
                                scope = EXCLUDED.scope,
                                exchange = EXCLUDED.exchange,
                                base_currency = EXCLUDED.base_currency,
                                country = EXCLUDED.country
                            """
                        ).format(instruments_table=Identifier(self.table_name)),
                        {
                            "instrument_id": instrument.instrument_id,
                            "symbol": instrument.symbol,
                            "name": instrument.name,
                            "asset_type": instrument.asset_type,
                            "scope": instrument.scope,
                            "exchange": instrument.exchange,
                            "base_currency": instrument.base_currency,
                            "country": instrument.country,
                        },
                    )
                cursor.execute(
                    SQL(
                        """
                        DELETE FROM {instruments_table}
                        WHERE symbol NOT IN (
                            SELECT UNNEST(%s::text[])
                        )
                        """
                    ).format(instruments_table=Identifier(self.table_name)),
                    ([instrument.symbol for instrument in instruments],),
                )
            else:
                cursor.execute(
                    SQL("DELETE FROM {instruments_table}").format(
                        instruments_table=Identifier(self.table_name)
                    )
                )
        self._connection.commit()

    def list_symbols(self) -> list[str]:
        with self._connection.cursor() as cursor:
            cursor.execute(
                SQL(
                    """
                    SELECT symbol
                    FROM {instruments_table}
                    WHERE symbol IS NOT NULL
                    ORDER BY COALESCE(instrument_id, 9223372036854775807), symbol
                    """
                ).format(instruments_table=Identifier(self.table_name))
            )
            rows = cursor.fetchall()
        self._connection.commit()
        return [str(row[0]).strip().upper() for row in rows if row[0]]

    def get_instrument_by_symbol(self, symbol: str) -> Instrument | None:
        with self._connection.cursor() as cursor:
            cursor.execute(
                SQL(
                    """
                    SELECT
                        instrument_id,
                        symbol,
                        name,
                        asset_type,
                        scope,
                        exchange,
                        base_currency,
                        country
                    FROM {instruments_table}
                    WHERE symbol = %s
                    """
                ).format(instruments_table=Identifier(self.table_name)),
                (symbol.strip().upper(),),
            )
            row = cursor.fetchone()
        self._connection.commit()

        if row is None:
            return None

        return Instrument(
            instrument_id=row[0],
            symbol=row[1],
            name=row[2],
            asset_type=row[3],
            scope=row[4],
            exchange=row[5],
            base_currency=row[6],
            country=row[7],
        )

    def close(self) -> None:
        self._connection.close()

    def _fetch_existing_columns(self, cursor: Any) -> set[str]:
        cursor.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_name = %s
            """,
            (self.table_name,),
        )
        rows = cursor.fetchall()
        return {str(row[0]) for row in rows}
