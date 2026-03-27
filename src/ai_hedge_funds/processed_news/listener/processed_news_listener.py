from __future__ import annotations

from datetime import datetime
import logging

from ai_hedge_funds.config import Settings
from ai_hedge_funds.messaging.abstractions.interfaces import MessageConsumer
from ai_hedge_funds.messaging.implementations.kafka_consumer_impl import (
    KafkaMessageConsumer,
)
from ai_hedge_funds.processed_news.repository.timescale_sentiment_repo import (
    TimescaleSentimentRepository,
)


class ProcessedNewsListener:
    def __init__(
        self,
        consumer: MessageConsumer,
        repository: TimescaleSentimentRepository,
        logger: logging.Logger,
    ) -> None:
        self.consumer = consumer
        self.repository = repository
        self.logger = logger

    @classmethod
    def from_settings(cls, settings: Settings) -> "ProcessedNewsListener":
        logging.basicConfig(
            level=getattr(logging, settings.log_level.upper(), logging.INFO),
            format="%(asctime)s %(levelname)s %(name)s - %(message)s",
        )
        logging.getLogger("kafka").setLevel(logging.WARNING)
        logger = logging.getLogger("ai_hedge_funds.sentiment_listener")
        logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))

        logger.info(
            "Starting sentiment listener for topic %s with Kafka at %s and TimescaleDB at %s:%s.",
            settings.kafka_topic_quotes,
            settings.kafka_bootstrap_servers,
            settings.timescale_host,
            settings.timescale_port,
        )

        consumer = KafkaMessageConsumer(
            topic="processed.news.v1",
            bootstrap_servers=settings.kafka_bootstrap_servers,
            group_id=settings.kafka_group_id_sentiment_listener,
            auto_offset_reset=settings.kafka_auto_offset_reset,
        )
        consumer.start()
        logger.info(
            "Kafka consumer connected to %s for topic processed.news.v1.",
            settings.kafka_bootstrap_servers,
        )

        repository = TimescaleSentimentRepository(
            host=settings.timescale_host,
            port=settings.timescale_port,
            database=settings.timescale_database,
            user=settings.timescale_user,
            password=settings.timescale_password,
            table_name=settings.timescale_sentiment_table,
        )
        logger.info(
            "Ensuring sentiment schema exists for table %s.",
            settings.timescale_sentiment_table,
        )
        repository.ensure_schema()
        logger.info("Listener startup complete.")

        return cls(
            consumer=consumer,
            repository=repository,
            logger=logger,
        )

    def run_forever(self) -> None:
        self.logger.info(
            "Sentiment listener is ready and waiting for processed news events."
        )
        try:
            for message in self.consumer:
                payload = message.value
                try:
                    event_id = str(payload["id"])
                    source = str(payload["source"])
                    headline = str(payload["headline"])
                    url = str(payload.get("url", ""))
                    url_hash = str(payload.get("url_hash", ""))
                    published_at = _parse_datetime(payload["published_at"])
                    collected_at = _parse_datetime(payload["collected_at"])
                    processed_at = _parse_datetime(payload["processed_at"])
                    language = str(payload.get("language", "en"))
                    symbols = [str(s) for s in (payload.get("symbols") or [])]
                    sectors = [str(s) for s in (payload.get("sectors") or [])]

                    sentiment = payload.get("sentiment") or {}
                    sentiment_label = str(sentiment.get("label", "neutral"))
                    sentiment_score = float(sentiment.get("score", 0.0))
                    sentiment_confidence = float(sentiment.get("confidence", 0.0))
                    sentiment_method = str(sentiment.get("method", "unknown"))

                    self.repository.save_event(
                        event_id=event_id,
                        source=source,
                        headline=headline,
                        url=url,
                        url_hash=url_hash,
                        published_at=published_at,
                        collected_at=collected_at,
                        processed_at=processed_at,
                        language=language,
                        symbols=symbols,
                        sectors=sectors,
                        sentiment_label=sentiment_label,
                        sentiment_score=sentiment_score,
                        sentiment_confidence=sentiment_confidence,
                        sentiment_method=sentiment_method,
                    )
                    self.consumer.commit()
                    self.logger.info(
                        "Stored %s [%s] symbols=%s sentiment=%s",
                        event_id,
                        headline[:60],
                        symbols,
                        sentiment_label,
                    )
                except Exception:
                    self.logger.exception(
                        "Failed to process message at offset %s", message.offset
                    )
        finally:
            self.consumer.close()
            self.repository.close()


def _parse_datetime(value: object) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))
