from __future__ import annotations

import asyncio
import json
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


async def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python -m ai_hedge_funds.news_system.entrypoints.run_scraper <url> [url2 ...]")
        sys.exit(1)

    urls = sys.argv[1:]

    from ai_hedge_funds.config import Settings
    from ai_hedge_funds.news_system.news_scraper.http_client import HttpClient
    from ai_hedge_funds.news_system.news_scraper.scraper import NewsScraper

    settings = Settings.from_env()
    http_client = HttpClient(
        scraperapi_key=settings.scraperapi_key,
        render=settings.scraperapi_render,
    )
    scraper = NewsScraper(http_client=http_client)

    results = await scraper.scrape_many(urls)

    for result in results:
        output = {
            "url": result.url,
            "headline": result.headline,
            "body": result.body[:500] + "..." if len(result.body) > 500 else result.body,
            "body_length": len(result.body),
            "author": result.author,
            "published_at": str(result.published_at) if result.published_at else None,
            "success": result.success,
            "error": result.error,
            "extractor_used": result.extractor_used,
        }
        print(json.dumps(output, indent=2))
        print()


if __name__ == "__main__":
    asyncio.run(main())
