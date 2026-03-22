from __future__ import annotations

from dataclasses import dataclass
import os

from ai_hedge_funds.config import load_dotenv


@dataclass(slots=True)
class SentimentSettings:
    model_name: str
    device: str
    max_tokens: int
    batch_size: int
    kafka_bootstrap_servers: str
    kafka_topic_in: str
    kafka_topic_out: str
    kafka_group_id: str

    @classmethod
    def from_env(cls) -> SentimentSettings:
        load_dotenv()
        return cls(
            model_name=os.getenv("SENTIMENT_MODEL_NAME", "ProsusAI/finbert"),
            device=os.getenv("SENTIMENT_DEVICE", "auto"),
            max_tokens=int(os.getenv("SENTIMENT_MAX_TOKENS", "400")),
            batch_size=int(os.getenv("SENTIMENT_BATCH_SIZE", "16")),
            kafka_bootstrap_servers=os.getenv(
                "KAFKA_BOOTSTRAP_SERVERS", "localhost:19092"
            ),
            kafka_topic_in=os.getenv("KAFKA_TOPIC_NEWS", "raw.news.v1"),
            kafka_topic_out=os.getenv("KAFKA_TOPIC_SENTIMENT", "sentiment.v1"),
            kafka_group_id=os.getenv(
                "KAFKA_GROUP_ID_SENTIMENT", "sentiment-analysis-group"
            ),
        )
