"""Shared run settings for both the interactive menu and the CLI flags."""
from __future__ import annotations

from dataclasses import dataclass, field

from .models import Protocol


@dataclass
class Settings:
    country: str = "US"                 # ISO code; "" = no filter
    protocols: list[Protocol] = field(default_factory=list)  # empty = all
    limit: int = 20                     # stop after this many fresh proxies
    timeout: float = 6.0                # seconds per check
    concurrency: int = 300
    max_candidates: int = 0             # 0 = check all
    output: str = "proxies.txt"
    fmt: str = "ip:port"                # "ip:port" or "url"
