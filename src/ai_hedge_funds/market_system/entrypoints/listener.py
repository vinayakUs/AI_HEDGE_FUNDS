from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging

from ai_hedge_funds.config import Settings
from ai_hedge_funds.market_system.domain.entities import Instrument, StockQuote
from ai_hedge_funds.market_system.implementations.instrument_catalog_impl import (
    index_instruments_by_symbol,
    load_instrument_catalog,
)
from ai_hedge_funds.market_system.implementations.instrument_repository_impl import (
    InstrumentRepository,
)
from ai_hedge_funds.market_system.implementations.timescale_quote_repository_impl import (
    ConsumedQuote,
    TimescaleQuoteRepository,
)
from ai_hedge_funds.messaging.abstractions.interfaces import MessageConsumer
from ai_hedge_funds.messaging.implementations.kafka_consumer_impl import (
    KafkaMessageConsumer,
)


@dataclass(slots=True)
class MarketQuoteListener:
    consumer: MessageConsumer
    quote_repository: TimescaleQuoteRepository
    instrument_repository: InstrumentRepository
    instruments: dict[str, Instrument]
    logger: logging.Logger

    @classmethod
    def from_settings(cls, settings: Settings) -> "MarketQuoteListener":
        logging.basicConfig(
            level=getattr(logging, settings.log_level.upper(), logging.INFO),
            format="%(asctime)s %(levelname)s %(name)s - %(message)s",
        )
        logging.getLogger("kafka").setLevel(logging.WARNING)
        logger = logging.getLogger("ai_hedge_funds.market_listener")
        logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))

        logger.info(
            "Starting market listener for topic %s with Kafka at %s and TimescaleDB at %s:%s.",
            settings.kafka_topic_quotes,
            settings.kafka_bootstrap_servers,
            settings.timescale_host,
            settings.timescale_port,
        )

        consumer = _build_consumer(settings, logger)

        logger.info(
            "Connecting to TimescaleDB database %s as %s.",
            settings.timescale_database,
            settings.timescale_user,
        )
        quote_repository = _build_quote_repository(settings, logger)
        instrument_repository = _build_instrument_repository(settings, logger)

        logger.info("Ensuring quote schema exists for table %s.", settings.timescale_quotes_table)
        quote_repository.ensure_schema()
        logger.info(
            "Ensuring instrument schema exists for table %s.",
            settings.timescale_instruments_table,
        )
        instrument_repository.ensure_schema()

        logger.info(
            "Loading instrument catalog from %s.",
            settings.instrument_catalog_path,
        )
        catalog_instruments = load_instrument_catalog(settings.instrument_catalog_path)
        logger.info(
            "Loaded %s instruments from catalog. Syncing instrument table %s.",
            len(catalog_instruments),
            settings.timescale_instruments_table,
        )
        instrument_repository.sync_instruments(catalog_instruments)
        logger.info(
            "Instrument table %s sync complete. Backfilling quote instrument IDs.",
            settings.timescale_instruments_table,
        )
        quote_repository.backfill_instrument_ids(settings.timescale_instruments_table)
        instruments = index_instruments_by_symbol(catalog_instruments)
        logger.info(
            "Listener startup complete with %s catalog instruments loaded.",
            len(instruments),
        )
        return cls(
            consumer=consumer,
            quote_repository=quote_repository,
            instrument_repository=instrument_repository,
            instruments=instruments,
            logger=logger,
        )

    def run_forever(self) -> None:
        subscription = self.consumer.subscription()
        topic_name = (
            next(iter(subscription))
            if subscription
            else "<no subscription>"
        )
        self.logger.info(
            "Listener is ready and waiting for quote events on topic %s.",
            topic_name,
        )
        try:
            for message in self.consumer:
                consumed_quote = ConsumedQuote(
                    quote=_parse_quote(message.value),
                    topic=message.topic,
                    partition=message.partition,
                    offset=message.offset,
                )
                instrument = self.instruments.get(consumed_quote.quote.symbol)
                if instrument is None:
                    instrument = Instrument(
                        instrument_id=None,
                        symbol=consumed_quote.quote.symbol,
                        name=None,
                        asset_type=None,
                        scope="GLOBAL",
                        exchange=None,
                        base_currency=consumed_quote.quote.currency,
                        country=None,
                    )
                self.instrument_repository.upsert_instruments([instrument])
                stored_instrument = self.instrument_repository.get_instrument_by_symbol(
                    consumed_quote.quote.symbol
                )
                self.quote_repository.save_consumed_quote(
                    consumed_quote,
                    instrument_id=(
                        stored_instrument.instrument_id
                        if stored_instrument is not None
                        else None
                    ),
                )
                self.consumer.commit()
                self.logger.info(
                    "Stored %s quote at offset %s in TimescaleDB.",
                    consumed_quote.quote.symbol,
                    consumed_quote.offset,
                )
        finally:
            self.consumer.close()
            self.quote_repository.close()
            self.instrument_repository.close()


def _parse_quote(payload: dict[str, object]) -> StockQuote:
    return StockQuote(
        symbol=str(payload["symbol"]),
        price=float(str(payload["price"])),
        open_price=_optional_float(payload.get("open_price")),
        high_price=_optional_float(payload.get("high_price")),
        low_price=_optional_float(payload.get("low_price")),
        volume=_optional_int(payload.get("volume")),
        timestamp=datetime.fromisoformat(str(payload["timestamp"])),
        source=str(payload["source"]),
        currency=_optional_str(payload.get("currency")),
        market_state=_optional_str(payload.get("market_state")),
    )


def _optional_float(value: object) -> float | None:
    return None if value is None else float(str(value))


def _optional_int(value: object) -> int | None:
    return None if value is None else int(str(value))


def _optional_str(value: object) -> str | None:
    return None if value is None else str(value)


def _build_consumer(
    settings: Settings,
    logger: logging.Logger,
) -> MessageConsumer:
    logger.info(
        "Connecting to Kafka bootstrap servers %s with group %s.",
        settings.kafka_bootstrap_servers,
        settings.kafka_group_id_quotes_listener,
    )
    try:
        consumer = KafkaMessageConsumer(
            topic=settings.kafka_topic_quotes,
            bootstrap_servers=settings.kafka_bootstrap_servers,
            group_id=settings.kafka_group_id_quotes_listener,
            auto_offset_reset=settings.kafka_auto_offset_reset,
        )
        consumer.start()
        logger.info(
            "Kafka consumer connected to %s for topic %s.",
            settings.kafka_bootstrap_servers,
            settings.kafka_topic_quotes,
        )
        return consumer
    except Exception:
        logger.exception(
            "Failed to initialize Kafka consumer for %s.",
            settings.kafka_bootstrap_servers,
        )
        raise


def _build_quote_repository(
    settings: Settings,
    logger: logging.Logger,
) -> TimescaleQuoteRepository:
    try:
        return TimescaleQuoteRepository(
            host=settings.timescale_host,
            port=settings.timescale_port,
            database=settings.timescale_database,
            user=settings.timescale_user,
            password=settings.timescale_password,
            table_name=settings.timescale_quotes_table,
        )
    except Exception:
        logger.exception(
            "Failed to connect quote repository to TimescaleDB at %s:%s.",
            settings.timescale_host,
            settings.timescale_port,
        )
        raise


def _build_instrument_repository(
    settings: Settings,
    logger: logging.Logger,
) -> InstrumentRepository:
    try:
        return InstrumentRepository(
            host=settings.timescale_host,
            port=settings.timescale_port,
            database=settings.timescale_database,
            user=settings.timescale_user,
            password=settings.timescale_password,
            table_name=settings.timescale_instruments_table,
        )
    except Exception:
        logger.exception(
            "Failed to connect instrument repository to TimescaleDB at %s:%s.",
            settings.timescale_host,
            settings.timescale_port,
        )
        raise
