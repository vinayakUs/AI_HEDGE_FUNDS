from __future__ import annotations

import json
import logging
from datetime import datetime

from kafka import KafkaConsumer

logger = logging.getLogger(__name__)


class ProcessedNewsConsumer:
    def __init__(
        self,
        bootstrap_servers: str,
        topic: str,
        group_id: str,
    ) -> None:
        self._bootstrap_servers = bootstrap_servers
        self._topic = topic
        self._group_id = group_id
        self._consumer: KafkaConsumer | None = None

    def _ensure_connected(self) -> KafkaConsumer:
        if self._consumer is None:
            self._consumer = KafkaConsumer(
                self._topic,
                bootstrap_servers=self._bootstrap_servers,
                group_id=self._group_id,
                auto_offset_reset="earliest",
                enable_auto_commit=True,
                value_deserializer=lambda m: json.loads(m.decode("utf-8")),
            )
            logger.info("Connected to Kafka: %s, topic: %s", self._bootstrap_servers, self._topic)
        return self._consumer

    def poll(self, timeout_ms: int = 1000) -> list[dict]:
        consumer = self._ensure_connected()
        records = consumer.poll(timeout_ms=timeout_ms, max_records=10)
        messages = []
        for tp, batch in records.items():
            for msg in batch:
                data = msg.value
                if "published_at" in data and isinstance(data["published_at"], str):
                    data["published_at"] = datetime.fromisoformat(data["published_at"])
                if "collected_at" in data and isinstance(data["collected_at"], str):
                    data["collected_at"] = datetime.fromisoformat(data["collected_at"])
                messages.append(data)
        return messages

    def close(self) -> None:
        if self._consumer:
            self._consumer.close()
            self._consumer = None
