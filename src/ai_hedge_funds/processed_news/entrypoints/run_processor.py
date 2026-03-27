from __future__ import annotations

import asyncio
import logging
import signal
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)


async def run_forever() -> None:
    from ai_hedge_funds.processed_news.config import ProcessedNewsSettings
    from ai_hedge_funds.processed_news.consumer.kafka_consumer import ProcessedNewsConsumer
    from ai_hedge_funds.processed_news.publisher.kafka_publisher import ProcessedNewsPublisher
    from ai_hedge_funds.processed_news.pipeline.enrichment_pipeline import EnrichmentPipeline
    from ai_hedge_funds.processed_news.enrichers.interfaces import IEnricher
    from ai_hedge_funds.processed_news.enrichers.symbol_enricher import SymbolEnricher
    from ai_hedge_funds.processed_news.enrichers.scraper_enricher import ScraperEnricher
    from ai_hedge_funds.processed_news.enrichers.sentiment_enricher import SentimentEnricher
    from ai_hedge_funds.messaging.implementations.kafka_producer_impl import KafkaMessageProducer
    from ai_hedge_funds.messaging.implementations.kafka_consumer_impl import KafkaMessageConsumer

    config = ProcessedNewsSettings.from_env()

    enrichers: list[IEnricher] = [SymbolEnricher()]

    if config.scraper_enabled:
        enrichers.append(
            ScraperEnricher(
                scraperapi_key=config.scraperapi_key,
                min_body_length=config.scraper_min_body_length,
            )
        )

    if config.sentiment_enabled:
        enrichers.append(
            SentimentEnricher(
                model_name=config.sentiment_model_name,
                device=config.sentiment_device,
            )
        )

    pipeline = EnrichmentPipeline(enrichers)

    consumer = ProcessedNewsConsumer(
        consumer=KafkaMessageConsumer(
            topic=config.kafka_topic_in,
            bootstrap_servers=config.kafka_bootstrap_servers,
            group_id=config.kafka_group_id,
            auto_offset_reset="earliest",
        ),
    )

    producer = KafkaMessageProducer(config.kafka_bootstrap_servers)
    publisher = ProcessedNewsPublisher(producer, config.kafka_topic_out)

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop_event.set)

    logger.info(
        "Processed news pipeline started. Reading from %s, writing to %s",
        config.kafka_topic_in,
        config.kafka_topic_out,
    )

    processed = 0
    while not stop_event.is_set():
        try:
            messages = await loop.run_in_executor(None, consumer.poll, 1000)
        except Exception as exc:
            logger.error("Consumer poll failed: %s", exc)
            await asyncio.sleep(1)
            continue

        for raw in messages:
            if stop_event.is_set():
                break
            try:
                event = await pipeline.process(raw)
                await publisher.publish(event)
                processed += 1
                logger.info(
                    "Processed %s | symbols=%s | sentiment=%s | total=%d",
                    event.headline[:60],
                    event.symbols,
                    event.sentiment.label if event.sentiment else "N/A",
                    processed,
                )
            except Exception as exc:
                logger.error("Failed to process message: %s", exc)

        if not messages:
            await asyncio.sleep(0.5)

    consumer.close()
    logger.info("Pipeline stopped. Total processed: %d", processed)


def main() -> None:
    asyncio.run(run_forever())


async def run_once() -> None:
    import json

    from ai_hedge_funds.processed_news.config import ProcessedNewsSettings
    from ai_hedge_funds.processed_news.consumer.kafka_consumer import ProcessedNewsConsumer
    from ai_hedge_funds.processed_news.publisher.kafka_publisher import ProcessedNewsPublisher
    from ai_hedge_funds.processed_news.pipeline.enrichment_pipeline import EnrichmentPipeline
    from ai_hedge_funds.processed_news.enrichers.interfaces import IEnricher
    from ai_hedge_funds.processed_news.enrichers.symbol_enricher import SymbolEnricher
    from ai_hedge_funds.processed_news.enrichers.scraper_enricher import ScraperEnricher
    from ai_hedge_funds.processed_news.enrichers.sentiment_enricher import SentimentEnricher
    from ai_hedge_funds.messaging.implementations.kafka_producer_impl import KafkaMessageProducer
    from ai_hedge_funds.messaging.implementations.kafka_consumer_impl import KafkaMessageConsumer

    config = ProcessedNewsSettings.from_env()

    enrichers: list[IEnricher] = [SymbolEnricher()]

    if config.scraper_enabled:
        enrichers.append(
            ScraperEnricher(
                scraperapi_key=config.scraperapi_key,
                min_body_length=config.scraper_min_body_length,
            )
        )

    if config.sentiment_enabled:
        enrichers.append(
            SentimentEnricher(
                model_name=config.sentiment_model_name,
                device=config.sentiment_device,
            )
        )

    pipeline = EnrichmentPipeline(enrichers)

    consumer = ProcessedNewsConsumer(
        consumer=KafkaMessageConsumer(
            topic=config.kafka_topic_in,
            bootstrap_servers=config.kafka_bootstrap_servers,
            group_id=config.kafka_group_id + "-once",
            auto_offset_reset="earliest",
        ),
    )

    loop = asyncio.get_running_loop()
    messages = await loop.run_in_executor(None, consumer.poll, 5000)
    consumer.close()

    if not messages:
        logger.info("No messages available in %s", config.kafka_topic_in)
        return

    raw = messages[0]
    logger.info("Processing: %s", raw.get("headline", "")[:80])

    event = await pipeline.process(raw)

    print(json.dumps(event.to_dict(), indent=2))

    producer = KafkaMessageProducer(config.kafka_bootstrap_servers)
    publisher = ProcessedNewsPublisher(producer, config.kafka_topic_out)
    await publisher.publish(event)
    logger.info("Published to %s", config.kafka_topic_out)


def main_once() -> None:
    asyncio.run(run_once())


if __name__ == "__main__":
    main()
