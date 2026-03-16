from __future__ import annotations

from typing import Any

from ai_hedge_funds.messaging.abstractions.interfaces import MessageProducer, MessageRecord

try:
    from kafka import KafkaProducer
    from kafka.errors import KafkaError, NoBrokersAvailable
except ImportError:  # pragma: no cover - optional dependency at runtime
    KafkaProducer = None  # type: ignore[assignment]
    KafkaError = Exception  # type: ignore[assignment]
    NoBrokersAvailable = Exception  # type: ignore[assignment]


class KafkaMessageProducer(MessageProducer):
    def __init__(
        self,
        bootstrap_servers: str,
        request_timeout_ms: int = 5_000,
        api_version_auto_timeout_ms: int = 5_000,
        max_block_ms: int = 5_000,
    ) -> None:
        self.bootstrap_servers = bootstrap_servers
        self.request_timeout_ms = request_timeout_ms
        self.api_version_auto_timeout_ms = api_version_auto_timeout_ms
        self.max_block_ms = max_block_ms
        self._producer: Any | None = None

    def send(self, record: MessageRecord) -> None:
        producer = self._get_producer()
        try:
            producer.send(record.topic, key=record.key, value=record.value)
        except KafkaError as exc:
            raise RuntimeError(
                f"Failed to send message to Kafka topic {record.topic!r}: {exc}"
            ) from exc

    def flush(self) -> None:
        producer = self._get_producer()
        try:
            producer.flush()
        except KafkaError as exc:
            raise RuntimeError(f"Failed to flush Kafka producer: {exc}") from exc

    def _get_producer(self) -> Any:
        if self._producer is not None:
            return self._producer

        if KafkaProducer is None:
            raise RuntimeError(
                "kafka-python is not installed. Install requirements to enable Kafka messaging."
            )

        try:
            self._producer = KafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                request_timeout_ms=self.request_timeout_ms,
                api_version_auto_timeout_ms=self.api_version_auto_timeout_ms,
                max_block_ms=self.max_block_ms,
            )
        except NoBrokersAvailable as exc:
            raise RuntimeError(
                "Kafka broker is unavailable at "
                f"{self.bootstrap_servers!r}. Start Kafka or update KAFKA_BOOTSTRAP_SERVERS."
            ) from exc
        return self._producer
