from __future__ import annotations

from dataclasses import dataclass
import os

from ai_hedge_funds.config import load_dotenv


@dataclass(slots=True)
class NewsSettings:
    collection_interval_seconds: int
    kafka_bootstrap_servers: str
    kafka_topic: str
    dedup_ttl_seconds: int
    et_markets_enabled: bool
    et_markets_url: str
    et_reports_enabled: bool
    et_reports_url: str
    livemint_markets_enabled: bool
    livemint_markets_url: str
    http_timeout_seconds: int
    http_retries: int

    @classmethod
    def from_env(cls) -> NewsSettings:
        load_dotenv()
        return cls(
            collection_interval_seconds=int(os.getenv("RSS_INTERVAL", "120")),
            kafka_bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092"),
            kafka_topic=os.getenv("KAFKA_TOPIC_NEWS", "raw.news.v1"),
            dedup_ttl_seconds=int(os.getenv("NEWS_DEDUP_TTL", "604800")),
            et_markets_enabled=os.getenv("RSS_ET_MARKETS_ENABLED", "true").lower() == "true",
            et_markets_url=os.getenv(
                "RSS_ET_MARKETS_URL",
                "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
            ),
            et_reports_enabled=os.getenv("RSS_ET_REPORTS_ENABLED", "true").lower() == "true",
            et_reports_url=os.getenv(
                "RSS_ET_REPORTS_URL",
                "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms",
            ),
            livemint_markets_enabled=os.getenv("RSS_LIVEMINT_MARKETS_ENABLED", "true").lower() == "true",
            livemint_markets_url=os.getenv(
                "RSS_LIVEMINT_MARKETS_URL",
                "https://www.livemint.com/rss/markets",
            ),
            http_timeout_seconds=int(os.getenv("RSS_HTTP_TIMEOUT", "10")),
            http_retries=int(os.getenv("RSS_HTTP_RETRIES", "3")),
        )
