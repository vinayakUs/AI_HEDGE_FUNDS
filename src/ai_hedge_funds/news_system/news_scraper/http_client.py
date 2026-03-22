from __future__ import annotations

import asyncio
import logging

import httpx

logger = logging.getLogger(__name__)

_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0",
]

_SCRAPERAPI_URL = "http://api.scraperapi.com"


class HttpClient:
    def __init__(
        self,
        timeout: int = 30,
        retries: int = 3,
        backoff_base: float = 0.5,
        scraperapi_key: str | None = None,
        render: bool = False,
    ) -> None:
        self._timeout = timeout
        self._retries = retries
        self._backoff_base = backoff_base
        self._agent_index = 0
        self._scraperapi_key = scraperapi_key or ""
        self._render = render

    def _next_user_agent(self) -> str:
        agent = _USER_AGENTS[self._agent_index % len(_USER_AGENTS)]
        self._agent_index += 1
        return agent

    async def fetch(self, url: str) -> str:
        if self._scraperapi_key:
            try:
                return await self._fetch_direct(url)
            except RuntimeError:
                logger.info("Direct fetch blocked, falling back to ScraperAPI for %s", url)
                return await self._fetch_via_scraperapi(url)
        return await self._fetch_direct(url)

    async def _fetch_via_scraperapi(self, url: str) -> str:
        last_exc: Exception | None = None
        for attempt in range(1, self._retries + 1):
            try:
                async with httpx.AsyncClient(
                    timeout=self._timeout,
                    follow_redirects=True,
                ) as client:
                    params = {
                        "api_key": self._scraperapi_key,
                        "url": url,
                    }
                    if self._render:
                        params["render"] = "true"

                    resp = await client.get(_SCRAPERAPI_URL, params=params)
                    resp.raise_for_status()
                    return resp.text
            except httpx.HTTPStatusError as exc:
                logger.warning(
                    "ScraperAPI attempt %d failed for %s: %s",
                    attempt, url, exc.response.status_code,
                )
                last_exc = exc
            except Exception as exc:
                last_exc = exc
                logger.debug("ScraperAPI attempt %d/%d failed for %s: %s", attempt, self._retries, url, exc)

            if attempt < self._retries:
                wait = self._backoff_base * (2 ** (attempt - 1))
                await asyncio.sleep(wait)

        raise RuntimeError(f"All ScraperAPI attempts failed for {url}") from last_exc

    async def _fetch_direct(self, url: str) -> str:
        last_exc: Exception | None = None
        for attempt in range(1, self._retries + 1):
            try:
                async with httpx.AsyncClient(
                    timeout=self._timeout,
                    follow_redirects=True,
                ) as client:
                    resp = await client.get(
                        url,
                        headers={
                            "User-Agent": self._next_user_agent(),
                            "Accept": "text/html,application/xhtml+xml",
                            "Accept-Language": "en-US,en;q=0.9",
                        },
                    )
                    resp.raise_for_status()
                    return resp.text
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in (403, 429):
                    logger.warning("Blocked on attempt %d for %s: %s", attempt, url, exc.response.status_code)
                    last_exc = exc
                else:
                    raise
            except Exception as exc:
                last_exc = exc
                logger.debug("Attempt %d/%d failed for %s: %s", attempt, self._retries, url, exc)

            if attempt < self._retries:
                wait = self._backoff_base * (2 ** (attempt - 1))
                await asyncio.sleep(wait)

        raise RuntimeError(f"All {self._retries} attempts failed for {url}") from last_exc
