"""Write fresh proxies to disk in common formats."""
from __future__ import annotations

from pathlib import Path

from .models import FreshProxy


def write_output(proxies: list[FreshProxy], path: Path, fmt: str) -> int:
    """Write *proxies* to *path* one per line; return the count written."""
    def line(p: FreshProxy) -> str:
        if fmt == "url":
            return p.as_url()
        return p.as_host_port()

    path.write_text("\n".join(line(p) for p in proxies) + ("\n" if proxies else ""),
                    encoding="utf-8")
    return len(proxies)
