"""Percorsi, permessi, data odierna e mascheramento dei dati personali."""
from __future__ import annotations

import hashlib
import os
import re
from datetime import date
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

SKILL_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = SKILL_DIR / "data"
TEMPLATES_DIR = SKILL_DIR / "templates"


def nalo_home() -> Path:
    """Archivio locale: ~/.nalo, oppure NALO_HOME (usato dai test)."""
    env = os.environ.get("NALO_HOME")
    return Path(env).expanduser() if env else Path.home() / ".nalo"


def ensure_private_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path, 0o700)
    except OSError:  # pragma: no cover - filesystem senza permessi POSIX
        pass
    return path


def private_write(path: Path, data: bytes | str) -> Path:
    """Scrive un file con permessi 600 (su POSIX) creandolo già ristretto."""
    ensure_private_dir(path.parent)
    if isinstance(data, str):
        data = data.encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    try:
        os.chmod(path, 0o600)
    except OSError:  # pragma: no cover
        pass
    return path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def today() -> date:
    """Data odierna; NALO_OGGI=AAAA-MM-GG la fissa (test e simulazioni)."""
    env = os.environ.get("NALO_OGGI")
    return date.fromisoformat(env) if env else date.today()


def parse_date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


# --- normalizzazione -------------------------------------------------------

_TRACKING = re.compile(r"^(utm_.*|fbclid|gclid|mc_eid|ref)$", re.I)


def normalize_url(url: str) -> str:
    """Normalizza un URL per la deduplica: host minuscolo, senza frammento,
    senza parametri di tracciamento e senza slash finale."""
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError(f"URL non valido: {url!r}")
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query) if not _TRACKING.match(k)])
    path = parts.path.rstrip("/") or ""
    netloc = parts.hostname.lower()
    if parts.port:
        netloc += f":{parts.port}"
    return urlunsplit((parts.scheme.lower(), netloc, path, query, ""))


def host_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().rstrip(".")


def domain_matches(host: str, domain: str) -> bool:
    """True se host coincide con il dominio o ne è un sottodominio."""
    host, domain = host.lower().rstrip("."), domain.lower().rstrip(".")
    return host == domain or host.endswith("." + domain)


# --- mascheramento ---------------------------------------------------------

def mask_word(word: str) -> str:
    return word[:1] + "***" if word else word


def mask_name(name: str) -> str:
    return " ".join(mask_word(w) for w in name.split())


def mask_email(email: str) -> str:
    if "@" not in email:
        return mask_word(email)
    local, domain = email.rsplit("@", 1)
    labels = domain.split(".")
    masked_domain = ".".join([mask_word(labels[0])] + labels[1:]) if len(labels) > 1 else mask_word(domain)
    return f"{mask_word(local)}@{masked_domain}"


def mask_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    return "***" + digits[-2:] if len(digits) > 2 else "***"


def mask_url(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.hostname}/***" if parts.hostname else "***"
