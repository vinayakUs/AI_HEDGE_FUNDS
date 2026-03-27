from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class IEnricher(ABC):
    @abstractmethod
    async def enrich(self, data: dict[str, Any]) -> dict[str, Any]: ...
