from __future__ import annotations

import asyncio
import logging
import signal

from ai_hedge_funds.news_system.config import NewsSettings
from ai_hedge_funds.news_system.dedup.file_store import FileDedupStore
from ai_hedge_funds.news_system.events.bus import NewsEventBus
from ai_hedge_funds.news_system.factory.rss_factory import NewsFeedFactory
from ai_hedge_funds.news_system.feeds.interfaces import INewsFeed
from ai_hedge_funds.news_system.pipeline.builder import build_pipeline
from ai_hedge_funds.news_system.pipeline.interfaces import IProcessingHandler
from ai_hedge_funds.news_system.publisher.kafka_publisher import KafkaNewsPublisher
from ai_hedge_funds.news_system.dedup.interfaces import IDedupStore
from ai_hedge_funds.messaging.implementations.kafka_producer_impl import KafkaMessageProducer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def run_tick(
    feeds: list[INewsFeed],
    pipeline: IProcessingHandler,
    event_bus: NewsEventBus,
    dedup_store: IDedupStore,
    dedup_ttl: int,
) -> int:
    import hashlib

    results = await asyncio.gather(
        *[feed.fetch() for feed in feeds],
        return_exceptions=True,
    )

    published = 0
    for result in results:
        if isinstance(result, Exception):
            logger.warning("Feed fetch failed: %s", result)
            continue

        for item in result:
            event = await pipeline.handle(item)
            if event is None:
                continue

            await event_bus.publish(event)
            await dedup_store.mark_seen(event.url_hash, dedup_ttl)
            published += 1

    return published


async def run_forever(config: NewsSettings) -> None:
    dedup_store = FileDedupStore("data/news_dedup.json")
    pipeline = build_pipeline(dedup_store)

    producer = KafkaMessageProducer(bootstrap_servers=config.kafka_bootstrap_servers)
    publisher = KafkaNewsPublisher(producer, config.kafka_topic)

    event_bus = NewsEventBus()
    event_bus.subscribe(publisher)

    feeds = NewsFeedFactory.create_all(config)

    logger.info(
        "Starting news collector: interval=%ds, feeds=%d, topic=%s",
        config.collection_interval_seconds,
        len(feeds),
        config.kafka_topic,
    )

    stop_event = asyncio.Event()

    def _signal_handler() -> None:
        logger.info("Shutdown signal received")
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _signal_handler)

    while not stop_event.is_set():
        try:
            count = await run_tick(
                feeds, pipeline, event_bus, dedup_store, config.dedup_ttl_seconds
            )
            if count:
                logger.info("Published %d new events to %s", count, config.kafka_topic)
            else:
                logger.debug("No new events this tick")
        except Exception:
            logger.exception("Error during collection tick")

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=config.collection_interval_seconds)
            break
        except asyncio.TimeoutError:
            pass

    logger.info("News collector stopped")


def main() -> None:
    config = NewsSettings.from_env()
    asyncio.run(run_forever(config))


if __name__ == "__main__":
    main()
