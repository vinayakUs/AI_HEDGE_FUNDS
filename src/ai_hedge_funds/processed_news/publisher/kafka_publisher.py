from __future__ import annotations

import json
import logging

from ai_hedge_funds.processed_news.domain.processed_news_event import ProcessedNewsEvent
from ai_hedge_funds.messaging.abstractions.interfaces import MessageProducer, MessageRecord

logger = logging.getLogger(__name__)


class ProcessedNewsPublisher:
    def __init__(self, producer: MessageProducer, topic: str) -> None:
        self._producer = producer
        self._topic = topic

    async def publish(self, event: ProcessedNewsEvent) -> None:
        key = event.source.encode()
        value = json.dumps(event.to_dict()).encode()
        record = MessageRecord(topic=self._topic, key=key, value=value)
        try:
            self._producer.send(record)
            self._producer.flush()
            logger.debug("Published %s to %s", event.id, self._topic)
        except Exception as exc:
            logger.error("Failed to publish %s: %s", event.id, exc)
            raise
