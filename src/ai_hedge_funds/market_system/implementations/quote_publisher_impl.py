from __future__ import annotations

from dataclasses import asdict
import json
import logging

from ai_hedge_funds.market_system.abstractions.interfaces import QuotePublisher
from ai_hedge_funds.market_system.domain.entities import StockQuote
from ai_hedge_funds.messaging.abstractions.interfaces import MessageProducer, MessageRecord


class KafkaQuotePublisher(QuotePublisher):
    def __init__(
        self,
        topic: str,
        producer: MessageProducer,
        logger: logging.Logger,
    ) -> None:
        self.topic = topic
        self.producer = producer
        self.logger = logger

    def publish(self, quotes: list[StockQuote]) -> None:
        if not quotes:
            return

        try:
            for quote in quotes:
                payload = {
                    **asdict(quote),
                    "timestamp": quote.timestamp.isoformat(),
                }
                self.producer.send(
                    MessageRecord(
                        topic=self.topic,
                        key=quote.symbol.encode("utf-8"),
                        value=json.dumps(payload).encode("utf-8"),
                    )
                )
            self.producer.flush()
        except RuntimeError as exc:
            self.logger.warning(
                "Skipping Kafka publish for topic %s because the broker is unavailable: %s",
                self.topic,
                exc,
            )
            return

        self.logger.info("Published %s quote events to topic %s.", len(quotes), self.topic)
