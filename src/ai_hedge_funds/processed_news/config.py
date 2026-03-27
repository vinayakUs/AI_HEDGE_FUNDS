from __future__ import annotations

from dataclasses import dataclass
import os

from ai_hedge_funds.config import load_dotenv


@dataclass(slots=True)
class ProcessedNewsSettings:
    kafka_bootstrap_servers: str
    kafka_topic_in: str
    kafka_topic_out: str
    kafka_group_id: str
    scraper_enabled: bool
    scraper_min_body_length: int
    scraperapi_key: str
    sentiment_enabled: bool
    sentiment_model_name: str
    sentiment_device: str

    @classmethod
    def from_env(cls) -> ProcessedNewsSettings:
        load_dotenv()
        return cls(
            kafka_bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092"),
            kafka_topic_in=os.getenv("KAFKA_TOPIC_NEWS", "raw.news.v1"),
            kafka_topic_out=os.getenv("KAFKA_TOPIC_PROCESSED", "processed.news.v1"),
            kafka_group_id=os.getenv("KAFKA_GROUP_ID_PROCESSED", "processed-news-group"),
            scraper_enabled=os.getenv("SCRAPER_ENABLED", "true").lower() == "true",
            scraper_min_body_length=int(os.getenv("SCRAPER_MIN_BODY_LENGTH", "500")),
            scraperapi_key=os.getenv("SCRAPERAPI_KEY", ""),
            sentiment_enabled=os.getenv("SENTIMENT_ENABLED", "true").lower() == "true",
            sentiment_model_name=os.getenv("SENTIMENT_MODEL_NAME", "ProsusAI/finbert"),
            sentiment_device=os.getenv("SENTIMENT_DEVICE", "auto"),
        )
