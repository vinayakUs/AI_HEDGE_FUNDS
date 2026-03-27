from __future__ import annotations

from ai_hedge_funds.app import create_app
from ai_hedge_funds.config import Settings
from ai_hedge_funds.market_system.entrypoints.listener import MarketQuoteListener
from ai_hedge_funds.market_system.entrypoints.runner import MarketSystemRunner


def main() -> None:
    app = create_app()
    app.run(host="0.0.0.0", port=5000, debug=app.config["ENVIRONMENT"] == "development")


def run_market_collector() -> None:
    settings = Settings.from_env()
    runner = MarketSystemRunner.from_settings(settings)
    runner.run_forever()


def run_market_collector_once() -> None:
    settings = Settings.from_env()
    runner = MarketSystemRunner.from_settings(settings)
    runner.run_once()


def run_market_listener() -> None:
    settings = Settings.from_env()
    listener = MarketQuoteListener.from_settings(settings)
    listener.run_forever()


def run_sentiment_listener() -> None:
    from ai_hedge_funds.processed_news.listener.processed_news_listener import (
        ProcessedNewsListener,
    )

    settings = Settings.from_env()
    listener = ProcessedNewsListener.from_settings(settings)
    listener.run_forever()


if __name__ == "__main__":
    main()
