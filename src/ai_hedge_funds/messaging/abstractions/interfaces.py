from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator, Protocol


@dataclass(frozen=True, slots=True)
class MessageRecord:
    topic: str
    key: bytes | None
    value: bytes


@dataclass(frozen=True, slots=True)
class ConsumedMessage:
    topic: str
    partition: int
    offset: int
    key: str | None
    value: object


class MessageProducer(Protocol):
    def send(self, record: MessageRecord) -> None:
        """Send a message record to the underlying transport."""
        ...

    def flush(self) -> None:
        """Flush buffered messages."""
        ...


class MessageConsumer(Protocol):
    def start(self) -> None:
        """Establish the underlying consumer connection."""
        ...

    def __iter__(self) -> Iterator[ConsumedMessage]:
        """Iterate over consumed messages from the underlying transport."""
        ...

    def subscription(self) -> set[str]:
        """Return the currently subscribed topics."""
        ...

    def commit(self) -> None:
        """Commit the current consumer position."""
        ...

    def close(self) -> None:
        """Close the consumer and release transport resources."""
        ...
