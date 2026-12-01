"""Extract and validate ip:port pairs from raw proxy list text."""
from __future__ import annotations

import ipaddress
import re

from .models import Protocol, Proxy

# Matches optional scheme + IPv4 + port; avoids matching version numbers and other noise.
_HOST_PORT_RE = re.compile(r"(?P<host>\d{1,3}(?:\.\d{1,3}){3}):(?P<port>\d{2,5})\b")
_PROXY_RE = re.compile(
    r"(?:(?P<scheme>https?|socks4|socks5)://)?(?P<host>\d{1,3}(?:\.\d{1,3}){3}):(?P<port>\d{2,5})\b",
    re.IGNORECASE,
)

_MAX_PORT = 65535
# HTTPS proxy lists use HTTP CONNECT in checker.py, so checking HTTP + SOCKS4 + SOCKS5 covers all schemes.
_DEFAULT_CHECK_PROTOCOLS = [Protocol.HTTP, Protocol.SOCKS4, Protocol.SOCKS5]


def _valid_pair(host: str, port: int) -> bool:
    if port < 1 or port > _MAX_PORT:
        return False
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_global


def parse_hosts(text: str) -> list[tuple[str, int]]:
    """Return valid public ip:port pairs found in *text*, de-duplicated in order."""
    seen: set[tuple[str, int]] = set()
    result: list[tuple[str, int]] = []

    for match in _HOST_PORT_RE.finditer(text):
        host = match.group("host")
        port = int(match.group("port"))
        if not _valid_pair(host, port):
            continue
        pair = (host, port)
        if pair not in seen:
            seen.add(pair)
            result.append(pair)

    return result


def parse_proxies(
    text: str,
    protocols: list[Protocol] | None = None,
) -> list[Proxy]:
    """Parse ``ip:port`` or ``scheme://ip:port`` entries from *text* into :class:`Proxy` candidates.

    Lines with an explicit scheme keep that scheme (filtered by *protocols* if set).
    Plain ``ip:port`` lines are expanded across *protocols* (or HTTP/SOCKS4/SOCKS5 when empty).
    """
    allowed = set(protocols) if protocols else None
    expand = list(protocols) if protocols else list(_DEFAULT_CHECK_PROTOCOLS)

    seen: set[tuple[str, int, Protocol]] = set()
    result: list[Proxy] = []

    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        for match in _PROXY_RE.finditer(line):
            host = match.group("host")
            port = int(match.group("port"))
            if not _valid_pair(host, port):
                continue
            scheme = match.group("scheme")
            if scheme:
                proto = Protocol(scheme.lower())
                if allowed is not None and proto not in allowed:
                    continue
                protos = [proto]
            else:
                protos = expand
            for proto in protos:
                key = (host, port, proto)
                if key not in seen:
                    seen.add(key)
                    result.append(Proxy(host, port, proto))

    return result
