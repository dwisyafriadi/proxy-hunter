"""Public proxy list sources.

Each source is fetched and parsed; no source is trusted alone. Every candidate
is later re-verified end-to-end by the checker, so a bad/offline source only
wastes a little bandwidth, never pollutes the result.

Freshness order matters: the fastest-updating sources are listed first
(ProxyScrape v4 ~1 menit, Proxifly ~5 menit, iplocate ~30 menit), then the
existing lists. All new URLs below were checked live on 2026-12-01 and
return plain-text ``ip:port`` (or ``protocol://ip:port``) lines, so the
existing ``parser.parse_hosts`` handles them without any change.
"""
from __future__ import annotations

from dataclasses import dataclass

from .models import Protocol


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    protocol: Protocol


def _proxylist(type_: str, country: str | None = None) -> Source:
    url = f"https://www.proxy-list.download/api/v1/get?type={type_}"
    if country:
        url += f"&country={country}"
    proto = Protocol(type_) if type_ in ("socks4", "socks5") else Protocol.HTTP
    return Source(f"proxy-list.download:{type_}", url, proto)


def _proxyscrape(protocol: str, country: str | None = None) -> Source:
    """ProxyScrape v4 free API — updated every minute, no key needed.

    ``protocol`` is http / socks4 / socks5 (no separate https feed;
    https-capable HTTP proxies come back in the http feed).
    """
    cc = country.lower() if country else "all"
    url = (
        "https://api.proxyscrape.com/v4/free-proxy-list/get"
        f"?request=display_proxies&protocol={protocol}"
        f"&proxy_format=ipport&format=text&country={cc}"
    )
    proto = Protocol(protocol) if protocol in ("socks4", "socks5") else Protocol.HTTP
    return Source(f"proxyscrape:{protocol}", url, proto)


def _raw(name: str, url: str, protocol: Protocol) -> Source:
    return Source(name, url, protocol)


def build_sources(country: str | None) -> list[Source]:
    sources: list[Source] = [
        # --- Fastest first: API + lists that refresh in minutes ---
        # ProxyScrape v4 API, refreshed every minute.
        _proxyscrape("http", country),
        _proxyscrape("socks4", country),
        _proxyscrape("socks5", country),
        # Proxifly, updated every 5 minutes.
        # Verified live: proxies/protocols/http/data.txt returns
        # ~9.7k lines of http://ip:port.
        _raw(
            "proxifly:http",
            "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/http/data.txt",
            Protocol.HTTP,
        ),
        _raw(
            "proxifly:https",
            "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/https/data.txt",
            Protocol.HTTPS,
        ),
        _raw(
            "proxifly:socks4",
            "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/socks4/data.txt",
            Protocol.SOCKS4,
        ),
        _raw(
            "proxifly:socks5",
            "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/socks5/data.txt",
            Protocol.SOCKS5,
        ),
        # iplocate, revalidated every 30 minutes. In a 2026-07-28 test of
        # 27 sources it had the highest live rate (11.7% for HTTP).
        # Verified live: protocols/http.txt returns plain ip:port lines.
        _raw(
            "iplocate:http",
            "https://raw.githubusercontent.com/iplocate/free-proxy-list/main/protocols/http.txt",
            Protocol.HTTP,
        ),
        _raw(
            "iplocate:https",
            "https://raw.githubusercontent.com/iplocate/free-proxy-list/main/protocols/https.txt",
            Protocol.HTTPS,
        ),
        _raw(
            "iplocate:socks4",
            "https://raw.githubusercontent.com/iplocate/free-proxy-list/main/protocols/socks4.txt",
            Protocol.SOCKS4,
        ),
        _raw(
            "iplocate:socks5",
            "https://raw.githubusercontent.com/iplocate/free-proxy-list/main/protocols/socks5.txt",
            Protocol.SOCKS5,
        ),
        # BlackSnowDot, advertised as updating every minute.
        _raw(
            "blacksnow:http",
            "https://raw.githubusercontent.com/BlackSnowDot/proxylist-update-every-minute/main/http.txt",
            Protocol.HTTP,
        ),
        _raw(
            "blacksnow:https",
            "https://raw.githubusercontent.com/BlackSnowDot/proxylist-update-every-minute/main/https.txt",
            Protocol.HTTPS,
        ),
        # --- Existing sources (kept as-is) ---
        # proxy-list.download supports country filtering directly.
        _proxylist("http", country),
        _proxylist("https", country),
        _proxylist("socks4", country),
        _proxylist("socks5", country),
        # Raw GitHub mirror lists (no country filter; geo-checked later).
        Source(
            "speedx:http",
            "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
            Protocol.HTTP,
        ),
        Source(
            "speedx:socks4",
            "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks4.txt",
            Protocol.SOCKS4,
        ),
        Source(
            "speedx:socks5",
            "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt",
            Protocol.SOCKS5,
        ),
        Source(
            "monosans:http",
            "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
            Protocol.HTTP,
        ),
        Source(
            "monosans:socks4",
            "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks4.txt",
            Protocol.SOCKS4,
        ),
        Source(
            "monosans:socks5",
            "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks5.txt",
            Protocol.SOCKS5,
        ),
        Source(
            "clarketm:http",
            "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt",
            Protocol.HTTP,
        ),
        Source(
            "hookzof:socks5",
            "https://raw.githubusercontent.com/hookzof/socks5_list/master/proxy.txt",
            Protocol.SOCKS5,
        ),
        Source(
            "roosterkid:socks5",
            "https://raw.githubusercontent.com/roosterkid/openproxylist/main/SOCKS5.txt",
            Protocol.SOCKS5,
        ),
        # --- More GitHub mirrors, same plain-text format ---
        # mmpx12 — 3,046 proxies, 8.1% passed all checks in a
        # 2026-12-01 benchmark, updated within the hour.
        # Verified live: master/http.txt returns plain ip:port lines.
        Source(
            "mmpx12:http",
            "https://raw.githubusercontent.com/mmpx12/proxy-list/master/http.txt",
            Protocol.HTTP,
        ),
        Source(
            "mmpx12:https",
            "https://raw.githubusercontent.com/mmpx12/proxy-list/master/https.txt",
            Protocol.HTTPS,
        ),
        Source(
            "mmpx12:socks4",
            "https://raw.githubusercontent.com/mmpx12/proxy-list/master/socks4.txt",
            Protocol.SOCKS4,
        ),
        Source(
            "mmpx12:socks5",
            "https://raw.githubusercontent.com/mmpx12/proxy-list/master/socks5.txt",
            Protocol.SOCKS5,
        ),
        # vakhov/fresh-proxy-list — 2,146 proxies, 5.0% passed in the
        # same 2026-12-01 benchmark.
        Source(
            "vakhov:http",
            "https://raw.githubusercontent.com/vakhov/fresh-proxy-list/master/http.txt",
            Protocol.HTTP,
        ),
        Source(
            "vakhov:https",
            "https://raw.githubusercontent.com/vakhov/fresh-proxy-list/master/https.txt",
            Protocol.HTTPS,
        ),
        Source(
            "vakhov:socks4",
            "https://raw.githubusercontent.com/vakhov/fresh-proxy-list/master/socks4.txt",
            Protocol.SOCKS4,
        ),
        Source(
            "vakhov:socks5",
            "https://raw.githubusercontent.com/vakhov/fresh-proxy-list/master/socks5.txt",
            Protocol.SOCKS5,
        ),
        # Zaeem20/FREE_PROXIES_LIST — 356 proxies, 8.3% passed in the
        # 2026-12-01 benchmark.
        Source(
            "zaeem:http",
            "https://raw.githubusercontent.com/Zaeem20/FREE_PROXIES_LIST/master/http.txt",
            Protocol.HTTP,
        ),
        Source(
            "zaeem:socks4",
            "https://raw.githubusercontent.com/Zaeem20/FREE_PROXIES_LIST/master/socks4.txt",
            Protocol.SOCKS4,
        ),
        Source(
            "zaeem:socks5",
            "https://raw.githubusercontent.com/Zaeem20/FREE_PROXIES_LIST/master/socks5.txt",
            Protocol.SOCKS5,
        ),
        # ShiftyTR — single mixed file, labelled HTTP (checker drops
        # anything that doesn't actually work as HTTP).
        Source(
            "shiftytr:http",
            "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/proxy.txt",
            Protocol.HTTP,
        ),
    ]
    return sources
