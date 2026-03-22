from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from ai_hedge_funds.news_system.dedup.interfaces import IDedupStore

logger = logging.getLogger(__name__)


class FileDedupStore(IDedupStore):
    def __init__(self, file_path: str = "data/news_dedup.json") -> None:
        self._path = Path(file_path)
        self._seen: dict[str, float] = {}
        self._dirty = False
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            now = time.time()
            self._seen = {
                k: v for k, v in raw.items() if v > now
            }
            expired = len(raw) - len(self._seen)
            if expired:
                logger.info("Cleaned %d expired entries from %s", expired, self._path)
        except (json.JSONDecodeError, TypeError) as exc:
            logger.warning("Failed to load dedup file %s: %s", self._path, exc)
            self._seen = {}

    def _save(self) -> None:
        if not self._dirty:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self._seen), encoding="utf-8")
        self._dirty = False

    async def is_seen(self, url_hash: str) -> bool:
        expiry = self._seen.get(url_hash)
        if expiry is None:
            return False
        if time.time() > expiry:
            del self._seen[url_hash]
            self._dirty = True
            return False
        return True

    async def mark_seen(self, url_hash: str, ttl_seconds: int) -> None:
        self._seen[url_hash] = time.time() + ttl_seconds
        self._dirty = True
        self._save()
