#!/usr/bin/env python3
"""Controllo mensile dei link del catalogo (solo libreria standard).

Per ogni voce controlla `fonte_ufficiale` e, se è un URL, `contatto`.
- ok: 2xx o 3xx;
- bloccato: 401, 403, 429 o 5xx (molti siti rifiutano i client automatici): da controllare a mano, non è un errore;
- rotto: 404, 410, DNS o connessione rifiutata: va corretto nel catalogo.
Scrive un report Markdown (--out) ed esce con 1 se c'è almeno un link rotto.
"""
from __future__ import annotations

import argparse
import json
import socket
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "plugins/nalo/skills/nalo/data/catalogo.json"
UA = "Nalo-linkcheck/0.1 (+https://github.com/Lucagiorgi95/Nalo)"


def check(url: str) -> tuple[str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as resp:
            return "ok", str(resp.status)
    except urllib.error.HTTPError as exc:
        if exc.code in (404, 410):
            return "rotto", f"HTTP {exc.code}"
        return "bloccato", f"HTTP {exc.code}"
    except urllib.error.URLError as exc:
        reason = exc.reason
        if isinstance(reason, (socket.gaierror, ConnectionRefusedError)):
            return "rotto", f"{type(reason).__name__}: {reason}"
        return "bloccato", str(reason)
    except (TimeoutError, socket.timeout, ssl.SSLError, ConnectionError) as exc:
        return "bloccato", f"{type(exc).__name__}: {exc}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="linkcheck.md")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    data = json.loads(CATALOG.read_text(encoding="utf-8"))
    rows, rotti = [], 0
    for b in data["broker"]:
        urls = {b["fonte_ufficiale"]}
        if b["contatto"].startswith("https://"):
            urls.add(b["contatto"])
        for url in sorted(urls):
            esito, dettaglio = check(url)
            rotti += esito == "rotto"
            rows.append(f"| `{b['id']}` | {'✔' if b['verificato'] else '✘'} | {url} | {esito} | {dettaglio} |")
    report = "\n".join([
        "# Controllo link del catalogo", "",
        f"Link rotti: **{rotti}**. I link 'bloccati' rifiutano i client automatici: controllali a mano.", "",
        "| Broker | Verificato | URL | Esito | Dettaglio |", "|---|---|---|---|---|", *rows, "",
    ])
    Path(args.out).write_text(report, encoding="utf-8")
    print(report)
    return 1 if rotti else 0


if __name__ == "__main__":
    sys.exit(main())
