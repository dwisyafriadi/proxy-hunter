"""Verify proxies end-to-end and geolocate their exit IP in one request.

A proxy is "fresh" only if it actually carries a request right now. We connect
through it to ipwho.is, which returns the exit IP and its country. That single
round trip proves (a) the proxy works and (b) its exit location — the exact two
properties we filter on.
"""
from __future__ import annotations

import asyncio
import time
from typing import Iterable

import aiohttp
from aiohttp_socks import ProxyConnector

from .models import FreshProxy, Protocol, Proxy

# ipwho.is returns {"success", "ip", "country_code", "city", ...}. No API key.
GEO_URL = "https://ipwho.is/"

# Only CONNECT-style proxies are supported; "https" lists are in practice plain
# HTTP CONNECT proxies, so both map to http:// here.
_PROTOCOL_SCHEME = {
    Protocol.HTTP: "http",
    Protocol.HTTPS: "http",
    Protocol.SOCKS4: "socks4",
    Protocol.SOCKS5: "socks5",
}


def _connector_url(proxy: Proxy) -> str:
    scheme = _PROTOCOL_SCHEME[proxy.protocol]
    return f"{scheme}://{proxy.host}:{proxy.port}"


async def _check_one(
    proxy: Proxy,
    semaphore: asyncio.Semaphore,
    timeout: aiohttp.ClientTimeout,
    country: str | None,
) -> FreshProxy | None:
    async with semaphore:
        start = time.monotonic()
        connector = ProxyConnector.from_url(_connector_url(proxy))
        try:
            async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
                async with session.get(GEO_URL) as response:
                    data = await response.json(content_type=None)
        except Exception:
            return None
        finally:
            await connector.close()

        if not isinstance(data, dict) or not data.get("success"):
            return None
        exit_country = data.get("country_code")
        if country and exit_country != country:
            return None

        latency_ms = int((time.monotonic() - start) * 1000)
        return FreshProxy(
            proxy=proxy,
            latency_ms=latency_ms,
            exit_ip=str(data.get("ip", "")),
            country=str(exit_country or ""),
            city=str(data.get("city", "") or ""),
        )


async def check_proxies(
    proxies: Iterable[Proxy],
    *,
    concurrency: int,
    timeout_seconds: float,
    country: str | None,
    limit: int = 0,
) -> list[FreshProxy]:
    """Return fresh proxies, ordered by latency.

    If *limit* > 0, stop once that many are found and cancel the remaining
    checks — the caller pays only for the work needed to reach the target.
    """
    semaphore = asyncio.Semaphore(concurrency)
    timeout = aiohttp.ClientTimeout(total=timeout_seconds, connect=timeout_seconds)
    tasks = [
        asyncio.create_task(_check_one(p, semaphore, timeout, country))
        for p in proxies
    ]

    fresh: list[FreshProxy] = []
    try:
        for done in asyncio.as_completed(tasks):
            result = await done
            if result is not None:
                fresh.append(result)
                if limit and len(fresh) >= limit:
                    break
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    fresh.sort(key=lambda p: p.latency_ms)
    return fresh
