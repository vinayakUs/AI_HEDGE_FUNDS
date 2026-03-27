from __future__ import annotations

import asyncio
import logging
from collections import deque
from typing import Any

from ai_hedge_funds.processed_news.enrichers.interfaces import IEnricher
from ai_hedge_funds.processed_news.extractors.symbol_fetcher import load_symbols

logger = logging.getLogger(__name__)

_WORD_CHARS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789")


class _TrieNode:
    __slots__ = ("children", "fail", "outputs", "depth")

    def __init__(self, depth: int = 0) -> None:
        self.children: dict[str, _TrieNode] = {}
        self.fail: _TrieNode | None = None
        self.outputs: list[tuple[str, str, str]] = []  # (name, symbol, sector)
        self.depth: int = depth


class AhoCorasick:
    def __init__(self) -> None:
        self.root = _TrieNode()

    def add(self, word: str, value: tuple[str, str, str]) -> None:
        node = self.root
        for ch in word:
            if ch not in node.children:
                node.children[ch] = _TrieNode(depth=node.depth + 1)
            node = node.children[ch]
        node.outputs.append(value)

    def build(self) -> None:
        queue: deque[_TrieNode] = deque()
        for child in self.root.children.values():
            child.fail = self.root
            queue.append(child)

        while queue:
            current = queue.popleft()
            for ch, child in current.children.items():
                queue.append(child)
                fail = current.fail
                while fail is not None and ch not in fail.children:
                    fail = fail.fail
                child.fail = fail.children[ch] if fail and ch in fail.children else self.root
                child.outputs.extend(child.fail.outputs)

    def search(self, text: str) -> list[tuple[int, int, tuple[str, str, str]]]:
        results: list[tuple[int, int, tuple[str, str, str]]] = []
        node = self.root
        for i, ch in enumerate(text):
            while node is not self.root and ch not in node.children:
                node = node.fail or self.root
            if ch in node.children:
                node = node.children[ch]
            else:
                node = self.root
            for output in node.outputs:
                results.append((i, node.depth, output))
        return results


_NAME_SUFFIXES = (" limited", " ltd", " ltd.", " inc", " inc.", " corp", " corp.", " co.", " company")


def _name_variations(name: str) -> list[str]:
    lower = name.lower().strip()
    variations = [lower]
    for suffix in _NAME_SUFFIXES:
        if lower.endswith(suffix):
            short = lower[: -len(suffix)].strip()
            if short:
                variations.append(short)
            break
    return variations


def _build_automaton(symbols: list[dict[str, str]]) -> AhoCorasick:
    automaton = AhoCorasick()
    seen: set[tuple[str, str]] = set()
    for entry in symbols:
        name = entry.get("name", "")
        symbol = entry.get("symbol", "")
        sector = entry.get("sector", "")
        if not symbol:
            continue
        value = (name, symbol, sector)
        if name:
            for variant in _name_variations(name):
                key = (variant, symbol)
                if key not in seen:
                    seen.add(key)
                    automaton.add(variant, value)
        sym_base = symbol.replace(".NS", "").replace("-", " ").lower()
        key = (sym_base, symbol)
        if key not in seen:
            seen.add(key)
            automaton.add(sym_base, value)
    automaton.build()
    return automaton


def _is_word_boundary(text: str, start: int, end: int) -> bool:
    if start > 0 and text[start - 1] in _WORD_CHARS:
        return False
    if end < len(text) - 1 and text[end + 1] in _WORD_CHARS:
        return False
    return True


_automaton: AhoCorasick | None = None


async def _init_automaton() -> AhoCorasick:
    global _automaton
    if _automaton is not None:
        return _automaton

    symbols = await load_symbols()
    if not symbols:
        logger.error("No symbols loaded, enricher will not match anything")
        _automaton = AhoCorasick()
        _automaton.build()
    else:
        _automaton = _build_automaton(symbols)
        logger.info("Symbol automaton built with %d entries", len(symbols))

    return _automaton


class SymbolEnricher(IEnricher):
    def __init__(self) -> None:
        self._ready = False

    async def _ensure_ready(self) -> None:
        if not self._ready:
            await _init_automaton()
            self._ready = True

    async def enrich(self, data: dict[str, Any]) -> dict[str, Any]:
        await self._ensure_ready()

        headline = data.get("headline", "") or ""
        body = data.get("body", "") or ""
        text = f"{headline} {body}".lower()

        symbols: set[str] = set()
        sectors: set[str] = set()

        if _automaton is None:
            return data

        for end_idx, depth, (name, symbol, sector) in _automaton.search(text):
            start_idx = end_idx - depth + 1
            if _is_word_boundary(text, start_idx, end_idx):
                symbols.add(symbol)
                if sector:
                    sectors.add(sector)

        data["symbols"] = list(symbols) or None
        data["sectors"] = list(sectors) or None
        return data
