from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os


def load_dotenv(dotenv_path: str = ".env") -> None:
    path = Path(dotenv_path)
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


@dataclass(slots=True)
class Settings:
    app_name: str
    app_env: str
    log_level: str
    secret_key: str
    data_dir: Path
    market_collection_interval_seconds: int
    market_request_timeout: int
    kafka_bootstrap_servers: str
    kafka_topic_quotes: str
    kafka_group_id_quotes_listener: str
    kafka_auto_offset_reset: str
    timescale_host: str
    timescale_port: int
    timescale_database: str
    timescale_user: str
    timescale_password: str
    timescale_quotes_table: str
    timescale_instruments_table: str
    instrument_catalog_path: Path
    scraperapi_key: str
    scraperapi_render: bool
    kafka_group_id_sentiment_listener: str
    timescale_sentiment_table: str

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        return cls(
            app_name=os.getenv("APP_NAME", "AI Hedge Funds"),
            app_env=os.getenv("APP_ENV", "development"),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            secret_key=os.getenv("SECRET_KEY", "dev-secret-key"),
            data_dir=Path(os.getenv("DATA_DIR", "data")),
            market_collection_interval_seconds=int(
                os.getenv("MARKET_COLLECTION_INTERVAL_SECONDS", "60")
            ),
            market_request_timeout=int(os.getenv("MARKET_REQUEST_TIMEOUT", "15")),
            kafka_bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092"),
            kafka_topic_quotes=os.getenv("KAFKA_TOPIC_QUOTES", "market.quotes.v1"),
            kafka_group_id_quotes_listener=os.getenv(
                "KAFKA_GROUP_ID_QUOTES_LISTENER",
                "market-quotes-timescale-listener",
            ),
            kafka_auto_offset_reset=os.getenv("KAFKA_AUTO_OFFSET_RESET", "earliest"),
            timescale_host=os.getenv("TIMESCALE_HOST", "localhost"),
            timescale_port=int(os.getenv("TIMESCALE_PORT", "5433")),
            timescale_database=os.getenv("TIMESCALE_DATABASE", "market_data"),
            timescale_user=os.getenv("TIMESCALE_USER", "market_app"),
            timescale_password=os.getenv("TIMESCALE_PASSWORD", "market_app"),
            timescale_quotes_table=os.getenv("TIMESCALE_QUOTES_TABLE", "market_quotes"),
            timescale_instruments_table=os.getenv(
                "TIMESCALE_INSTRUMENTS_TABLE", "instruments"
            ),
            instrument_catalog_path=Path(
                os.getenv("INSTRUMENT_CATALOG_PATH", "data/instruments.json")
            ),
            scraperapi_key=os.getenv("SCRAPERAPI_KEY", ""),
            scraperapi_render=os.getenv("SCRAPERAPI_RENDER", "false").lower() == "true",
            kafka_group_id_sentiment_listener=os.getenv(
                "KAFKA_GROUP_ID_SENTIMENT_LISTENER",
                "sentiment-news-timescale-listener",
            ),
            timescale_sentiment_table=os.getenv(
                "TIMESCALE_SENTIMENT_TABLE", "processed_news"
            ),
        )

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
