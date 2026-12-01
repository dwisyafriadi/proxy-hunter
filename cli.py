"""Command-line interface for the proxy hunter.

With no arguments, ``python -m proxy_hunter`` opens an interactive menu; with
arguments it runs non-interactively (handy for scripts and cron).
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from . import __version__
from .checker import check_proxies
from .menu import run_menu
from .models import FreshProxy, Protocol, Proxy
from .output import write_output
from .parser import parse_hosts, parse_proxies
from .settings import Settings
from .sources import build_sources

_UA = "Mozilla/5.0 (ProxyHunter; +https://github.com/) proxy-hunter/0.1"


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="proxy-hunter",
        description="Hunt fresh, working proxies filtered by exit country.",
    )
    parser.add_argument("--country", default="US",
                        help="ISO country code to filter by (default: US). "
                             "Pass an empty string '' for no filter.")
    parser.add_argument("--protocol", action="append",
                        choices=[p.value for p in Protocol],
                        help="Only check this protocol (repeatable). Default: all.")
    parser.add_argument("--concurrency", type=int, default=300,
                        help="Simultaneous checks (default: 300).")
    parser.add_argument("--timeout", type=float, default=6.0,
                        help="Seconds to wait per proxy (default: 6).")
    parser.add_argument("--limit", type=int, default=20,
                        help="Stop once this many fresh proxies are found "
                             "(default: 20).")
    parser.add_argument("--max-candidates", type=int, default=0,
                        help="Only check the first N candidates "
                             "(0 = all). Useful for a quick sample.")
    parser.add_argument("-o", "--output", default="proxies.txt",
                        help="Output file (default: proxies.txt).")
    parser.add_argument("--format", choices=["ip:port", "url"],
                        default="ip:port",
                        help="Line format (default: ip:port).")
    parser.add_argument("--check-file", default="",
                        help="Check existing proxies from a local file (e.g. proxies.txt) "
                             "instead of hunting online sources.")
    parser.add_argument("--no-save", action="store_true",
                        help="When using --check-file, print results without writing the output file.")
    parser.add_argument("--version", action="version", version=__version__)
    return parser.parse_args(argv)


def settings_from_args(args: argparse.Namespace) -> Settings:
    return Settings(
        country=args.country,
        protocols=[Protocol(p) for p in args.protocol] if args.protocol else [],
        limit=args.limit,
        timeout=args.timeout,
        concurrency=args.concurrency,
        max_candidates=args.max_candidates,
        output=args.output,
        fmt=args.format,
    )


def _dedupe_proxies(proxies: list[Proxy]) -> list[Proxy]:
    seen: set[tuple[str, int, Protocol]] = set()
    out: list[Proxy] = []
    for p in proxies:
        key = (p.host, p.port, p.protocol)
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def _run(coro):
    """Run *coro* on a fresh loop, silencing Windows-proactor teardown noise.

    aiohttp on the Windows ProactorEventLoop emits "Exception in callback
    _call_connection_lost -> ConnectionResetError" when a remote peer forcibly
    drops a connection during socket shutdown. It is benign transport teardown
    that happens after aiohttp has already handled the failure; we drop only
    that, and keep the default handler for everything else.
    """
    loop = asyncio.new_event_loop()
    default_handler = loop.get_exception_handler()

    def handler(loop, context):
        exc = context.get("exception")
        if isinstance(exc, (ConnectionResetError, ConnectionAbortedError)):
            return
        if default_handler is not None:
            default_handler(loop, context)
        else:
            loop.default_exception_handler(context)

    loop.set_exception_handler(handler)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def hunt(settings: Settings) -> int:
    """Fetch, verify, and write proxies according to *settings*. Return exit code."""
    import aiohttp

    sources = build_sources(settings.country or None)

    candidates: list[Proxy] = []

    async def gather() -> None:
        sem = asyncio.Semaphore(20)
        timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession(headers={"User-Agent": _UA}, timeout=timeout) as s:
            async def fetch_one(src):
                async with sem:
                    try:
                        async with s.get(src.url) as r:
                            text = await r.text()
                        hosts = parse_hosts(text)
                        return [Proxy(h, p, src.protocol) for h, p in hosts]
                    except Exception:
                        return []
            for batch in await asyncio.gather(*(fetch_one(s) for s in sources)):
                candidates.extend(batch)

    _run(gather())

    candidates = _dedupe_proxies(candidates)
    print(f"[*] {len(candidates)} unique candidates from {len(sources)} sources")

    if settings.protocols:
        allowed = set(settings.protocols)
        candidates = [p for p in candidates if p.protocol in allowed]
        print(f"[*] filtered to {len(candidates)} by protocol")

    if settings.max_candidates:
        candidates = candidates[: settings.max_candidates]

    fresh = _run(
        check_proxies(
            candidates,
            concurrency=settings.concurrency,
            timeout_seconds=settings.timeout,
            country=settings.country or None,
            limit=settings.limit,
        )
    )

    out_path = Path(settings.output)
    count = write_output(fresh, out_path, settings.fmt)
    print(f"[+] {count} fresh proxies written to {out_path}")

    for p in fresh[:10]:
        print(f"    {p.proxy}  {p.latency_ms}ms  {p.country}/{p.city}")

    return 0 if count else 1


def _dedupe_fresh_endpoints(fresh: list[FreshProxy]) -> list[FreshProxy]:
    """Keep the fastest working protocol per (host, port) so ip:port output has no duplicates."""
    seen: set[tuple[str, int]] = set()
    out: list[FreshProxy] = []
    for item in fresh:
        key = (item.proxy.host, item.proxy.port)
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def check_file(settings: Settings, input_path: Path, *, save: bool = True) -> int:
    """Verify proxies loaded from *input_path* and optionally save alive ones."""
    if not input_path.exists():
        print(f"[!] File tidak ditemukan: {input_path}")
        return 1

    text = input_path.read_text(encoding="utf-8", errors="ignore")
    candidates = parse_proxies(text, settings.protocols or None)
    if not candidates:
        print(f"[!] Tidak ada proxy valid di {input_path}")
        return 1

    if settings.max_candidates:
        candidates = candidates[: settings.max_candidates]

    unique_endpoints = {(p.host, p.port) for p in candidates}
    country_note = f"filter negara: {settings.country}" if settings.country else "semua negara"
    print(
        f"[*] Memeriksa {len(unique_endpoints)} proxy ({len(candidates)} cek, "
        f"{country_note}, timeout {settings.timeout:g}s) dari {input_path}..."
    )

    fresh = _run(
        check_proxies(
            candidates,
            concurrency=settings.concurrency,
            timeout_seconds=settings.timeout,
            country=settings.country or None,
            limit=0,
        )
    )
    fresh = _dedupe_fresh_endpoints(fresh)
    dead = len(unique_endpoints) - len(fresh)
    print(f"[+] Hidup: {len(fresh)} / {len(unique_endpoints)} proxy ({dead} mati/tidak cocok)")

    for p in fresh[:50]:
        loc = f"{p.country}/{p.city}" if p.city else p.country
        print(f"    {p.proxy.url:<28}  {p.latency_ms:>4}ms  {loc}")
    if len(fresh) > 50:
        print(f"    ... dan {len(fresh) - 50} proxy lainnya")

    if save:
        out_path = Path(settings.output)
        if not fresh and out_path.resolve() == input_path.resolve():
            print(f"[!] Tidak ada proxy hidup; {out_path} tidak ditimpa.")
        else:
            count = write_output(fresh, out_path, settings.fmt)
            print(f"[+] {count} proxy hidup ditulis ke {out_path}")

    return 0 if fresh else 1


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]

    # Non-interactive: explicit flags.
    if args:
        parsed = _parse_args(args)
        settings = settings_from_args(parsed)
        if parsed.check_file:
            return check_file(settings, Path(parsed.check_file), save=not parsed.no_save)
        return hunt(settings)

    # Interactive: menu, looping so the user can tweak and re-run.
    settings = Settings()
    while True:
        choice = run_menu(settings)
        if choice is None:
            print("Sampai jumpa.")
            return 0
        settings = choice.settings
        if choice.action == "check_file":
            check_file(settings, Path(choice.input_file), save=choice.save_output)
        else:
            hunt(settings)
        print()


if __name__ == "__main__":
    raise SystemExit(main())
