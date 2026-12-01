"""Interactive menu for picking hunt settings without typing flags.

Kept dependency-free (plain ``input``) and ASCII-only so it renders cleanly in
any Windows console code page.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from .models import Protocol
from .settings import Settings


@dataclass
class MenuChoice:
    action: str  # "hunt" | "check_file"
    settings: Settings
    input_file: str = ""
    save_output: bool = True

_PROTOCOL_CHOICES = [
    (0, "Semua", []),
    (1, "HTTP", [Protocol.HTTP]),
    (2, "HTTPS", [Protocol.HTTPS]),
    (3, "SOCKS4", [Protocol.SOCKS4]),
    (4, "SOCKS5", [Protocol.SOCKS5]),
    (5, "HTTP + HTTPS", [Protocol.HTTP, Protocol.HTTPS]),
    (6, "SOCKS4 + SOCKS5", [Protocol.SOCKS4, Protocol.SOCKS5]),
]


def _read(prompt: str, default: str) -> str:
    try:
        raw = input(f"  {prompt} [{default}]: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        raise SystemExit(0)
    return raw or str(default)


def _read_int(prompt: str, default: int, minimum: int, maximum: int | None = None) -> int:
    while True:
        raw = _read(prompt, default)
        try:
            value = int(raw)
        except ValueError:
            print("    x Masukkan angka.")
            continue
        if value < minimum or (maximum is not None and value > maximum):
            span = f"{minimum}-{maximum}" if maximum is not None else f">= {minimum}"
            print(f"    x Harus {span}.")
            continue
        return value


def _read_float(prompt: str, default: float, minimum: float) -> float:
    while True:
        raw = _read(prompt, default)
        try:
            value = float(raw)
        except ValueError:
            print("    x Masukkan angka.")
            continue
        if value < minimum:
            print(f"    x Harus >= {minimum:g}.")
            continue
        return value


def _protocol_label(protocols: list[Protocol]) -> str:
    if not protocols:
        return "Semua (http, https, socks4, socks5)"
    return ", ".join(p.value for p in protocols)


def _choose_protocol(current: list[Protocol]) -> list[Protocol]:
    print("\n  Pilih protokol:")
    for num, label, _ in _PROTOCOL_CHOICES:
        print(f"    {num}. {label}")
    choice = _read_int("Pilihan", 0, 0, len(_PROTOCOL_CHOICES) - 1)
    return _PROTOCOL_CHOICES[choice][2]


def _draw(settings: Settings) -> None:
    print()
    print("=" * 48)
    print("             PROXY HUNTER  -  Menu")
    print("=" * 48)
    print(f"  1. Negara (exit)     : {settings.country or 'SEMUA'}")
    print(f"  2. Protokol          : {_protocol_label(settings.protocols)}")
    print(f"  3. Target (jumlah)   : {settings.limit} proxy")
    print(f"  4. Timeout / proxy   : {settings.timeout:g} detik")
    print(f"  5. Concurrency       : {settings.concurrency}")
    print(f"  6. Max kandidat cek  : "
          f"{'semua' if not settings.max_candidates else settings.max_candidates}")
    print(f"  7. File output       : {settings.output}")
    print(f"  8. Format            : {settings.fmt}")
    print("-" * 48)
    print("  9. > MULAI BERBURU")
    print(f" 10. > CEK PROXY DARI FILE ({settings.output})")
    print("  0. Keluar")
    print("=" * 48)


def run_menu(settings: Settings) -> MenuChoice | None:
    """Show the menu until the user starts a hunt, checks a file, or quits.

    Returns a :class:`MenuChoice` on action, ``None`` on "quit".
    """
    while True:
        _draw(settings)
        choice = _read("Pilih", "9")

        if choice == "0":
            return None
        if choice == "1":
            raw = _read("Kode negara (kosong = semua negara)", settings.country)
            settings = replace(settings, country=raw.strip().upper() or "")
        elif choice == "2":
            settings = replace(settings, protocols=_choose_protocol(settings.protocols))
        elif choice == "3":
            settings = replace(
                settings,
                limit=_read_int("Jumlah proxy fresh yang dicari", settings.limit, 1),
            )
        elif choice == "4":
            settings = replace(
                settings,
                timeout=_read_float("Timeout per proxy (detik)", settings.timeout, 1.0),
            )
        elif choice == "5":
            settings = replace(
                settings,
                concurrency=_read_int("Concurrency", settings.concurrency, 1, 2000),
            )
        elif choice == "6":
            settings = replace(
                settings,
                max_candidates=_read_int(
                    "Max kandidat yang dicek (0 = semua)", settings.max_candidates, 0
                ),
            )
        elif choice == "7":
            settings = replace(settings, output=_read("File output", settings.output))
        elif choice == "8":
            fmt = _read("Format (ip:port / url)", settings.fmt).strip().lower()
            if fmt not in ("ip:port", "url"):
                print("    x Format tidak dikenal, pakai ip:port.")
                fmt = "ip:port"
            settings = replace(settings, fmt=fmt)
        elif choice == "9":
            return MenuChoice(action="hunt", settings=settings)
        elif choice == "10":
            input_file = _read("File input proxy", settings.output)
            save_raw = _read(
                "Simpan hasil hidup ke file (- = tidak simpan)",
                settings.output,
            ).strip()
            if save_raw == "-":
                return MenuChoice(
                    action="check_file",
                    settings=settings,
                    input_file=input_file,
                    save_output=False,
                )
            settings = replace(settings, output=save_raw)
            return MenuChoice(
                action="check_file",
                settings=settings,
                input_file=input_file,
                save_output=True,
            )
        else:
            print("    x Pilihan tidak dikenal.")
