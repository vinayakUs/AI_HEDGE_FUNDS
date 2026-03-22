from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class SentimentResult:
    label: str
    score: float
    confidence: float
    method: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "score": round(self.score, 4),
            "confidence": round(self.confidence, 4),
            "method": self.method,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SentimentResult:
        return cls(
            label=data["label"],
            score=float(data["score"]),
            confidence=float(data["confidence"]),
            method=data["method"],
        )
