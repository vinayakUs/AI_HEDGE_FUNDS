from __future__ import annotations

import json
from typing import Any, Iterator

from ai_hedge_funds.messaging.abstractions.interfaces import (
    ConsumedMessage,
    MessageConsumer,
)

try:
    from kafka import KafkaConsumer
    from kafka.errors import KafkaError, NoBrokersAvailable
except ImportError:  # pragma: no cover - optional dependency at runtime
    KafkaConsumer = None  # type: ignore[assignment]
    KafkaError = Exception  # type: ignore[assignment]
    NoBrokersAvailable = Exception  # type: ignore[assignment]


class KafkaMessageConsumer(MessageConsumer):
    def __init__(
        self,
        topic: str,
        bootstrap_servers: str,
        group_id: str,
        auto_offset_reset: str,
    ) -> None:
        self.topic = topic
        self.bootstrap_servers = bootstrap_servers
        self.group_id = group_id
        self.auto_offset_reset = auto_offset_reset
        self._consumer: Any | None = None

    def start(self) -> None:
        self._get_consumer()

    def __iter__(self) -> Iterator[ConsumedMessage]:
        consumer = self._get_consumer()
        for message in consumer:
            yield ConsumedMessage(
                topic=message.topic,
                partition=message.partition,
                offset=message.offset,
                key=message.key,
                value=message.value,
            )

    def subscription(self) -> set[str]:
        consumer = self._get_consumer()
        return set(consumer.subscription() or set())

    def commit(self) -> None:
        consumer = self._get_consumer()
        try:
            consumer.commit()
        except KafkaError as exc:
            raise RuntimeError(f"Failed to commit Kafka consumer offsets: {exc}") from exc

    def close(self) -> None:
        if self._consumer is None:
            return
        self._consumer.close()

    def _get_consumer(self) -> Any:
        if self._consumer is not None:
            return self._consumer

        if KafkaConsumer is None:
            raise RuntimeError(
                "kafka-python is not installed. Install requirements to enable Kafka messaging."
            )

        try:
            self._consumer = KafkaConsumer(
                self.topic,
                bootstrap_servers=self.bootstrap_servers,
                group_id=self.group_id,
                auto_offset_reset=self.auto_offset_reset,
                enable_auto_commit=False,
                value_deserializer=lambda value: json.loads(value.decode("utf-8")),
                key_deserializer=lambda key: key.decode("utf-8") if key is not None else None,
            )
        except NoBrokersAvailable as exc:
            raise RuntimeError(
                "Kafka broker is unavailable at "
                f"{self.bootstrap_servers!r}. Start Kafka or update KAFKA_BOOTSTRAP_SERVERS."
            ) from exc
        return self._consumer
