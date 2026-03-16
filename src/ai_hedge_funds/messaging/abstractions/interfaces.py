from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class MessageRecord:
    topic: str
    key: bytes | None
    value: bytes


class MessageProducer(Protocol):
    def send(self, record: MessageRecord) -> None:
        """Send a message record to the underlying transport."""
        ...

    def flush(self) -> None:
        """Flush buffered messages."""
        ...
