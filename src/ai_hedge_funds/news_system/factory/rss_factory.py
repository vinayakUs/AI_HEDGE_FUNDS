from __future__ import annotations

from ai_hedge_funds.news_system.feeds.interfaces import INewsFeed
from ai_hedge_funds.news_system.feeds.et_markets import EtMarketsFeed
from ai_hedge_funds.news_system.feeds.et_reports import EtReportsFeed
from ai_hedge_funds.news_system.feeds.livemint_markets import LiveMintMarketsFeed


class NewsFeedFactory:
    _registry: dict[str, type[INewsFeed]] = {
        "et_markets": EtMarketsFeed,
        "et_reports": EtReportsFeed,
        "livemint_markets": LiveMintMarketsFeed,
    }

    @classmethod
    def register(cls, name: str, feed_cls: type[INewsFeed]) -> None:
        cls._registry[name] = feed_cls

    @classmethod
    def create(cls, name: str, **kwargs: object) -> INewsFeed:
        feed_cls = cls._registry.get(name)
        if not feed_cls:
            raise ValueError(f"Unknown feed: {name}")
        return feed_cls(**kwargs)

    @classmethod
    def create_all(cls, config: object) -> list[INewsFeed]:
        feeds: list[INewsFeed] = []
        cfg = config

        if getattr(cfg, "et_markets_enabled", False):
            feeds.append(
                EtMarketsFeed(
                    url=getattr(cfg, "et_markets_url", ""),
                    timeout=getattr(cfg, "http_timeout_seconds", 10),
                    retries=getattr(cfg, "http_retries", 3),
                )
            )

        if getattr(cfg, "et_reports_enabled", False):
            feeds.append(
                EtReportsFeed(
                    url=getattr(cfg, "et_reports_url", ""),
                    timeout=getattr(cfg, "http_timeout_seconds", 10),
                    retries=getattr(cfg, "http_retries", 3),
                )
            )

        if getattr(cfg, "livemint_markets_enabled", False):
            feeds.append(
                LiveMintMarketsFeed(
                    url=getattr(cfg, "livemint_markets_url", ""),
                    timeout=getattr(cfg, "http_timeout_seconds", 10),
                    retries=getattr(cfg, "http_retries", 3),
                )
            )

        return feeds
