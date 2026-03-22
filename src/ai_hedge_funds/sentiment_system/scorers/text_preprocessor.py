from __future__ import annotations

import re


class TextPreprocessor:
    def __init__(self, max_tokens: int = 400) -> None:
        self._max_tokens = max_tokens
        self._html_tag_re = re.compile(r"<[^>]+>")
        self._whitespace_re = re.compile(r"\s+")

    def preprocess(self, headline: str, body: str | None) -> str:
        text = self._concatenate(headline, body)
        text = self._strip_html(text)
        text = self._clean_whitespace(text)
        text = self._truncate(text)
        return text

    def _concatenate(self, headline: str, body: str | None) -> str:
        if not body:
            return headline.strip()
        return f"{headline.strip()} {body.strip()}"

    def _strip_html(self, text: str) -> str:
        return self._html_tag_re.sub("", text)

    def _clean_whitespace(self, text: str) -> str:
        return self._whitespace_re.sub(" ", text).strip()

    def _truncate(self, text: str) -> str:
        words = text.split()
        if len(words) <= self._max_tokens:
            return text
        return " ".join(words[: self._max_tokens])
