# Proxy Hunter

Hunt fresh, working proxies filtered by exit country (US by default).

## Install

```bash
pip install -r requirements.txt
```

## Usage

### Menu interaktif (default)

Jalankan tanpa argumen untuk membuka menu pilihan — tinggal ketik nomornya:

```bash
python -m proxy_hunter
```

```
================================================
             PROXY HUNTER  -  Menu
================================================
  1. Negara (exit)     : US
  2. Protokol          : Semua (http, https, socks4, socks5)
  3. Target (jumlah)   : 20 proxy
  4. Timeout / proxy   : 6 detik
  5. Concurrency       : 300
  6. Max kandidat cek  : semua
  7. File output       : proxies.txt
  8. Format            : ip:port
------------------------------------------------
  9. > MULAI BERBURU
 10. > CEK PROXY DARI FILE (proxies.txt)
  0. Keluar
================================================
Pilih [9]:
```

Pilih nomor untuk mengubah pengaturan, lalu `9` untuk berburu proxy baru atau
`10` untuk mengecek ulang proxy yang sudah ada di file lokal (default
`proxies.txt`, mendukung format `ip:port` maupun `scheme://ip:port`). Setelah
selesai kembali ke menu, jadi bisa langsung coba konfigurasi lain. `0` untuk
keluar.

### Mode flag (untuk script / otomatisasi)

```bash
# Only SOCKS5, stop after 20 working proxies, write URLs
python -m proxy_hunter --protocol socks5 --limit 20 --format url -o us_socks5.txt

# Other country, tighter timeout
python -m proxy_hunter --country JP --timeout 5

# Check existing proxies from proxies.txt and keep only alive US proxies
python -m proxy_hunter --check-file proxies.txt

# Check proxies.txt across all countries without overwriting the file
python -m proxy_hunter --check-file proxies.txt --country "" --no-save
```

## How it works

1. **Fetch** — pulls `ip:port` candidates from public proxy lists
   (proxy-list.download, TheSpeedX, monosans, clarketm, hookzof, roosterkid).
2. **Dedupe** — collapses repeats across sources (host, port, protocol).
3. **Verify** — connects through every candidate to `ipwho.is`; a proxy is kept
   only if it actually carries the request. The response supplies the exit IP,
   country, city, and latency, so one round trip proves both *working* and
   *US-exit*.
4. **Output** — writes the survivors, sorted by latency, one per line.

A proxy is considered **fresh** only if it answered *during this run* — no
cached, reputation-based, or timestamp-based guesses.

## Options

| Flag | Default | Meaning |
|------|---------|---------|
| `--country` | `US` | Exit country ISO code; `''` disables the filter |
| `--protocol` | all | Restrict to `http`/`https`/`socks4`/`socks5` (repeatable) |
| `--concurrency` | `300` | Simultaneous checks |
| `--timeout` | `6` | Seconds to wait per proxy |
| `--limit` | `20` | Stop after N fresh proxies |
| `--max-candidates` | `0` | Check only the first N candidates (`0` = all) |
| `-o, --output` | `proxies.txt` | Output file |
| `--format` | `ip:port` | `ip:port` or `url` |
| `--check-file` | `""` | Check existing proxies from a local file instead of hunting online |
| `--no-save` | `false` | With `--check-file`, print results without writing the output file |

## Notes

- Free public proxies are unreliable and churn constantly; results are a
  snapshot of what worked at run time, not a stable pool.
- The geo filter trusts `ipwho.is`'s exit-country lookup, which can be wrong for
  some hosting ranges. Verify anything sensitive yourself.
- Respect the terms and rate limits of the sources and of `ipwho.is`.
