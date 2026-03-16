from __future__ import annotations

from dataclasses import dataclass

from ai_hedge_funds.market_system.abstractions.interfaces import SymbolProvider
from ai_hedge_funds.market_system.implementations.instrument_repository_impl import (
    InstrumentRepository,
)

@dataclass(slots=True)
class InstrumentTableSymbolProvider(SymbolProvider):
    repository: InstrumentRepository

    def list_symbols(self) -> list[str]:
        return self.repository.list_symbols()
