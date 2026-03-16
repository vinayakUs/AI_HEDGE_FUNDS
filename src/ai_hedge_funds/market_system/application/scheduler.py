from __future__ import annotations

from dataclasses import dataclass
import logging
import time

from ai_hedge_funds.market_system.application.use_cases import CollectQuotesUseCase


@dataclass(slots=True)
class CollectionScheduler:
    collect_quotes_use_case: CollectQuotesUseCase
    interval_seconds: int
    logger: logging.Logger

    def run_forever(self) -> None:
        while True:
            started_at = time.monotonic()
            try:
                self.collect_quotes_use_case.execute()
            except Exception:
                self.logger.exception("Market collection cycle failed.")

            elapsed = time.monotonic() - started_at
            sleep_for = max(1, self.interval_seconds - int(elapsed))
            time.sleep(sleep_for)

    def run_once(self) -> int:
        return self.collect_quotes_use_case.execute()

