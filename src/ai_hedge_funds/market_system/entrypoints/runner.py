from __future__ import annotations

from dataclasses import dataclass
import logging

from ai_hedge_funds.config import Settings
from ai_hedge_funds.messaging.implementations.kafka_producer_impl import KafkaMessageProducer
from ai_hedge_funds.market_system.application.scheduler import CollectionScheduler
from ai_hedge_funds.market_system.application.use_cases import CollectQuotesUseCase
from ai_hedge_funds.market_system.implementations.instrument_catalog_impl import (
    load_instrument_catalog,
)
from ai_hedge_funds.market_system.implementations.instrument_repository_impl import (
    InstrumentRepository,
)
from ai_hedge_funds.market_system.implementations.market_data_provider_impl import (
    YahooFinanceProvider,
)
from ai_hedge_funds.market_system.implementations.quote_publisher_impl import (
    KafkaQuotePublisher,
)
from ai_hedge_funds.market_system.implementations.symbol_provider_impl import (
    InstrumentTableSymbolProvider,
)
from ai_hedge_funds.market_system.implementations.timescale_quote_repository_impl import (
    TimescaleQuoteRepository,
)


@dataclass(slots=True)
class MarketSystemRunner:
    scheduler: CollectionScheduler
    quote_repository: TimescaleQuoteRepository
    instrument_repository: InstrumentRepository

    @classmethod
    def from_settings(cls, settings: Settings) -> "MarketSystemRunner":
        logging.basicConfig(
            level=getattr(logging, settings.log_level.upper(), logging.INFO),
            format="%(asctime)s %(levelname)s %(name)s - %(message)s",
        )
        logging.getLogger("kafka").setLevel(logging.WARNING)
        logger = logging.getLogger("ai_hedge_funds.market_system")
        logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
        kafka_message_producer = KafkaMessageProducer(
            bootstrap_servers=settings.kafka_bootstrap_servers
        )
        quote_repository = TimescaleQuoteRepository(
            host=settings.timescale_host,
            port=settings.timescale_port,
            database=settings.timescale_database,
            user=settings.timescale_user,
            password=settings.timescale_password,
            table_name=settings.timescale_quotes_table,
        )
        instrument_repository = InstrumentRepository(
            host=settings.timescale_host,
            port=settings.timescale_port,
            database=settings.timescale_database,
            user=settings.timescale_user,
            password=settings.timescale_password,
            table_name=settings.timescale_instruments_table,
        )
        quote_repository.ensure_schema()
        instrument_repository.ensure_schema()
        instrument_repository.sync_instruments(
            load_instrument_catalog(settings.instrument_catalog_path)
        )

        use_case = CollectQuotesUseCase(
            symbols=InstrumentTableSymbolProvider(repository=instrument_repository),
            provider=YahooFinanceProvider(
                timeout_seconds=settings.market_request_timeout,
                logger=logger,
            ),
            publisher=KafkaQuotePublisher(
                topic=settings.kafka_topic_quotes,
                producer=kafka_message_producer,
                logger=logger,
            ),
            logger=logger,
        )
        scheduler = CollectionScheduler(
            collect_quotes_use_case=use_case,
            interval_seconds=settings.market_collection_interval_seconds,
            logger=logger,
        )
        return cls(
            scheduler=scheduler,
            quote_repository=quote_repository,
            instrument_repository=instrument_repository,
        )

    def run_once(self) -> int:
        try:
            return self.scheduler.run_once()
        finally:
            self.quote_repository.close()
            self.instrument_repository.close()

    def run_forever(self) -> None:
        try:
            self.scheduler.run_forever()
        finally:
            self.quote_repository.close()
            self.instrument_repository.close()
