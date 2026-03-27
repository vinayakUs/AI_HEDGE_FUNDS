from __future__ import annotations

import logging
import time
from datetime import datetime

from ai_hedge_funds.messaging.abstractions.interfaces import MessageConsumer

logger = logging.getLogger(__name__)


class ProcessedNewsConsumer:
    def __init__(
        self,
        consumer: MessageConsumer,
    ) -> None:
        self._consumer = consumer
        self._started = False

    def _ensure_started(self) -> None:
        if not self._started:
            self._consumer.start()
            self._started = True
            logger.info(
                "ProcessedNewsConsumer started, subscribed topics: %s",
                self._consumer.subscription(),
            )

    def poll(self, timeout_ms: int = 1000) -> list[dict]:
        self._ensure_started()
        deadline = time.monotonic() + timeout_ms / 1000.0
        messages: list[dict] = []

        for consumed in self._consumer:
            if time.monotonic() >= deadline:
                break

            data = consumed.value
            if isinstance(data, dict):
                if "published_at" in data and isinstance(data["published_at"], str):
                    data["published_at"] = datetime.fromisoformat(data["published_at"])
                if "collected_at" in data and isinstance(data["collected_at"], str):
                    data["collected_at"] = datetime.fromisoformat(data["collected_at"])
            messages.append(data)

        return messages

    def close(self) -> None:
        if self._started:
            self._consumer.close()
            self._started = False
