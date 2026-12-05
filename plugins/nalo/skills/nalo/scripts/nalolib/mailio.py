"""Invio SMTP e lettura IMAP opzionali. Nessuna dipendenza esterna.

Configurazione da variabili d'ambiente (nessun file di configurazione):
  NALO_SMTP_HOST, NALO_SMTP_PORT (465 = TLS implicito, altrimenti STARTTLS obbligatorio), NALO_SMTP_USER
  NALO_IMAP_HOST, NALO_IMAP_PORT (default 993), NALO_IMAP_USER
Password: vedi secrets.py.
"""
from __future__ import annotations

import hashlib
import imaplib
import os
import re
import smtplib
import ssl
from datetime import date
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr
from pathlib import Path

from . import NaloError
from .credenziali import get_secret
from .util import private_write

_MESI = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
REF_RE = re.compile(r"NALO-(\d{5})")


def _env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if not value:
        raise NaloError(f"Configura la variabile d'ambiente {name} (vedi references/email.md)")
    return value


def smtp_send(files: list[Path], utente_default: str) -> None:
    """Invia i file .eml così come sono stati confermati."""
    host = _env("NALO_SMTP_HOST")
    port = int(os.environ.get("NALO_SMTP_PORT", "465"))
    user = os.environ.get("NALO_SMTP_USER", utente_default)
    password = get_secret("smtp")
    ctx = ssl.create_default_context()
    if port == 465:
        server = smtplib.SMTP_SSL(host, port, context=ctx, timeout=30)
    else:
        server = smtplib.SMTP(host, port, timeout=30)
        server.starttls(context=ctx)  # mai in chiaro
    try:
        server.login(user, password)
        for path in files:
            with open(path, "rb") as fh:
                server.send_message(BytesParser(policy=policy.SMTP).parse(fh))
    finally:
        try:
            server.quit()
        except smtplib.SMTPException:
            pass


def _imap_date(d: date) -> str:
    return f"{d.day:02d}-{_MESI[d.month - 1]}-{d.year}"


def imap_fetch(since: date, utente_default: str) -> list[dict]:
    """Scarica (in sola lettura, senza segnare come lette) le email ricevute dal `since`.
    Restituisce i metadati; il filtro per broker lo fa il chiamante."""
    host = _env("NALO_IMAP_HOST")
    port = int(os.environ.get("NALO_IMAP_PORT", "993"))
    user = os.environ.get("NALO_IMAP_USER", utente_default)
    try:
        password = get_secret("imap")
    except NaloError:
        password = get_secret("smtp")
    conn = imaplib.IMAP4_SSL(host, port, ssl_context=ssl.create_default_context())
    out: list[dict] = []
    try:
        conn.login(user, password)
        conn.select("INBOX", readonly=True)
        typ, data = conn.search(None, "SINCE", _imap_date(since))
        if typ != "OK":
            raise NaloError("Ricerca IMAP non riuscita")
        for num in data[0].split():
            typ, parts = conn.fetch(num, "(BODY.PEEK[])")
            if typ != "OK" or not parts or not isinstance(parts[0], tuple):
                continue
            raw = parts[0][1]
            msg = BytesParser(policy=policy.default).parsebytes(raw, headersonly=True)
            digest = hashlib.sha256(raw).hexdigest()
            out.append({
                "raw": raw,
                "sha256": digest,
                "mittente": parseaddr(str(msg.get("From", "")))[1].lower(),
                "oggetto": str(msg.get("Subject", "")),
                "data": str(msg.get("Date", "")),
            })
    finally:
        try:
            conn.logout()
        except (imaplib.IMAP4.error, OSError):
            pass
    return out


def save_raw(dest_dir: Path, item: dict) -> Path:
    path = dest_dir / f"{item['sha256'][:16]}.eml"
    if not path.exists():
        private_write(path, item["raw"])
    return path
