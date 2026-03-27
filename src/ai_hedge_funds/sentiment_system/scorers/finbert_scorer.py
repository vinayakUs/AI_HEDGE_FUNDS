from __future__ import annotations

import logging
import threading
from typing import Any

from ai_hedge_funds.sentiment_system.domain.sentiment_result import SentimentResult
from ai_hedge_funds.sentiment_system.scorers.text_preprocessor import TextPreprocessor

logger = logging.getLogger(__name__)


class FinbertScorer:
    def __init__(
        self,
        model_name: str = "ProsusAI/finbert",
        device: str = "auto",
        max_tokens: int = 400,
    ) -> None:
        self._model_name = model_name
        self._device = self._resolve_device(device)
        self._preprocessor = TextPreprocessor(max_tokens=max_tokens)
        self._pipeline: Any = None
        self._lock = threading.Lock()

    def _resolve_device(self, device: str) -> int:
        if device == "cpu":
            return -1
        if device == "cuda":
            import torch

            if not torch.cuda.is_available():
                logger.warning("CUDA not available, falling back to CPU")
                return -1
            return 0
        if device == "auto":
            import torch

            return 0 if torch.cuda.is_available() else -1
        raise ValueError(f"Unknown device: {device}")

    def _ensure_loaded(self) -> None:
        if self._pipeline is not None:
            return
        with self._lock:
            if self._pipeline is not None:
                return
            self._load_model()

    def _load_model(self) -> None:
        from transformers import pipeline

        logger.info("Loading FinBERT model: %s", self._model_name)
        try:
            self._pipeline = pipeline(
                task="sentiment-analysis",
                model=self._model_name,
                tokenizer=self._model_name,
                top_k=None,
                device=self._device,
                truncation=True,
                max_length=512,
            )
            logger.info(
                "FinBERT loaded on %s",
                "GPU" if self._device >= 0 else "CPU",
            )
        except RuntimeError as exc:
            if "CUDA out of memory" in str(exc) and self._device >= 0:
                logger.warning("GPU OOM, falling back to CPU")
                self._device = -1
                self._pipeline = pipeline(
                    task="sentiment-analysis",
                    model=self._model_name,
                    tokenizer=self._model_name,
                    top_k=None,
                    device=-1,
                    truncation=True,
                    max_length=512,
                )
            else:
                raise

    def score(self, headline: str, body: str | None = None) -> SentimentResult:
        if not headline or not headline.strip():
            return SentimentResult(
                label="neutral", score=0.0, confidence=0.0, method="finbert"
            )

        self._ensure_loaded()
        text = self._preprocessor.preprocess(headline, body)

        try:
            raw = self._pipeline(text)
            return self._to_result(raw[0])
        except Exception as exc:
            logger.error("Inference failed: %s", exc)
            return SentimentResult(
                label="neutral", score=0.0, confidence=0.0, method="finbert"
            )

    def score_many(
        self, items: list[tuple[str, str | None]]
    ) -> list[SentimentResult]:
        if not items:
            return []

        self._ensure_loaded()

        neutral = SentimentResult(
            label="neutral", score=0.0, confidence=0.0, method="finbert"
        )
        results = [neutral] * len(items)

        texts = []
        valid_indices = []
        for i, (headline, body) in enumerate(items):
            if headline and headline.strip():
                texts.append(self._preprocessor.preprocess(headline, body))
                valid_indices.append(i)

        if not texts:
            return results

        try:
            raw_results = self._pipeline(texts)
            for idx, raw in zip(valid_indices, raw_results):
                results[idx] = self._to_result(raw)
        except Exception as exc:
            logger.error("Batch inference failed: %s", exc)

        return results

    @staticmethod
    def _to_result(raw: list[dict]) -> SentimentResult:
        probs = {item["label"]: item["score"] for item in raw}
        p_pos = probs.get("positive", 0.0)
        p_neg = probs.get("negative", 0.0)
        p_neu = probs.get("neutral", 0.0)

        label = max(probs, key=probs.get)
        score = p_pos - p_neg
        confidence = max(p_pos, p_neg, p_neu)

        return SentimentResult(
            label=label,
            score=round(score, 4),
            confidence=round(confidence, 4),
            method="finbert",
        )
