"""Core data types for the proxy hunter."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Protocol(str, Enum):
    HTTP = "http"
    HTTPS = "https"
    SOCKS4 = "socks4"
    SOCKS5 = "socks5"


@dataclass(frozen=True)
class Proxy:
    host: str
    port: int
    protocol: Protocol

    @property
    def url(self) -> str:
        return f"{self.protocol.value}://{self.host}:{self.port}"

    def __str__(self) -> str:
        return f"{self.host}:{self.port}"


@dataclass(frozen=True)
class FreshProxy:
    proxy: Proxy
    latency_ms: int
    exit_ip: str
    country: str
    city: str = ""

    def as_url(self) -> str:
        return self.proxy.url

    def as_host_port(self) -> str:
        return f"{self.proxy.host}:{self.proxy.port}"
