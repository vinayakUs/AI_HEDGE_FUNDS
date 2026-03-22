from __future__ import annotations

import json
import logging
from datetime import datetime

from ai_hedge_funds.news_system.domain.raw_news_event import RawNewsEvent
from ai_hedge_funds.news_system.events.interfaces import INewsListener
from ai_hedge_funds.messaging.abstractions.interfaces import MessageProducer, MessageRecord

logger = logging.getLogger(__name__)


def _serialize_event(event: RawNewsEvent) -> bytes:
    data = {
        "id": event.id,
        "source": event.source,
        "headline": event.headline,
        "body": event.body,
        "url": event.url,
        "url_hash": event.url_hash,
        "published_at": event.published_at.isoformat(),
        "collected_at": event.collected_at.isoformat(),
        "language": event.language,
        "symbols": event.symbols,
    }
    return json.dumps(data).encode()


class KafkaNewsPublisher(INewsListener):
    def __init__(self, producer: MessageProducer, topic: str) -> None:
        self._producer = producer
        self._topic = topic

    async def on_news(self, event: RawNewsEvent) -> None:
        key = event.source.encode()
        value = _serialize_event(event)
        record = MessageRecord(topic=self._topic, key=key, value=value)
        try:
            self._producer.send(record)
            self._producer.flush()
            logger.debug("Published event %s to %s", event.id, self._topic)
        except Exception as exc:
            logger.error("Failed to publish event %s: %s", event.id, exc)
            raise
