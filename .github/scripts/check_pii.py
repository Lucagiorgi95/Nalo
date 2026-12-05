#!/usr/bin/env python3
"""Controllo contro i dati personali nel repository (solo libreria standard).

Cerca nei file tracciati e, con --history, in tutta la cronologia git
(contenuti, messaggi e autori dei commit):
- indirizzi email non in allowlist (contatti ufficiali del catalogo, domini di esempio);
- codici fiscali italiani, IBAN, numeri di cellulare italiani;
- file che non devono mai finire nel repo (*.db, *.eml fuori da tests/fixtures, archivio .nalo).
Esce con 1 se trova qualcosa.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "plugins/nalo/skills/nalo/data/catalogo.json"
ALLOWLIST = ROOT / ".github/pii-allowlist.txt"

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
CF = re.compile(r"\b[A-Z]{6}\d{2}[A-EHLMPRST]\d{2}[A-Z]\d{3}[A-Z]\b")
IBAN = re.compile(r"\bIT\d{2}[A-Z]\d{10}[0-9A-Z]{12}\b")
CELL_IT = re.compile(r"(?<![\d.])(?:\+39[ .-]?)?3\d{2}[ .-]?\d{6,7}(?![\d.])")
SAFE_DOMAINS = re.compile(r"(^|\.)example\.(com|org|net)$|^users\.noreply\.github\.com$|^anthropic\.com$|\.invalid$")
FILE_VIETATI = re.compile(r"(^|/)\.nalo/|\.db$|\.sqlite3?$|(^|/)\.env(\.|$)")


def allowlist() -> set[str]:
    allowed: set[str] = set()
    if CATALOG.exists():
        allowed |= {e.lower() for e in EMAIL.findall(CATALOG.read_text(encoding="utf-8"))}
    if ALLOWLIST.exists():
        for line in ALLOWLIST.read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].strip().lower()
            if line:
                allowed.add(line)
    return allowed


def scan_text(text: str, where: str, allowed: set[str]) -> list[str]:
    problems = []
    for email in set(EMAIL.findall(text)):
        dom = email.rsplit("@", 1)[1].lower()
        if email.lower() not in allowed and not SAFE_DOMAINS.search(dom):
            problems.append(f"{where}: email non in allowlist: {email}")
    for rx, label in ((CF, "codice fiscale"), (IBAN, "IBAN"), (CELL_IT, "cellulare italiano")):
        for m in set(rx.findall(text)):
            problems.append(f"{where}: possibile {label}: {m}")
    return problems


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", check=True).stdout


def check_tree(allowed: set[str]) -> list[str]:
    problems = []
    for name in git("ls-files", "-z").split("\0"):
        if not name:
            continue
        if FILE_VIETATI.search(name) or (name.endswith(".eml") and not name.startswith("tests/fixtures/")):
            problems.append(f"{name}: tipo di file vietato nel repository")
            continue
        path = ROOT / name
        if path.suffix.lower() in {".png", ".jpg", ".ico", ".pdf"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        problems += scan_text(text, name, allowed)
    return problems


def check_history(allowed: set[str]) -> list[str]:
    problems = []
    for line in git("log", "--all", "--format=%H%x00%ae%x00%ce").splitlines():
        sha, author, committer = line.split("\0")
        for who in {author, committer}:
            if not SAFE_DOMAINS.search(who.rsplit("@", 1)[-1].lower()) and who.lower() not in allowed:
                problems.append(f"commit {sha[:10]}: email dell'autore non anonima: {who}")
    problems += scan_text(git("log", "--all", "--format=%B"), "messaggi di commit", allowed)
    for name in set(git("log", "--all", "--name-only", "--format=").split()):
        if FILE_VIETATI.search(name) or (name.endswith(".eml") and not name.startswith("tests/fixtures/")):
            problems.append(f"cronologia: file vietato presente in un commit: {name}")
    diff = git("log", "--all", "-p", "--format=", "--no-color", "--", ".", ":(exclude)*.png")
    added = "\n".join(l[1:] for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++"))
    problems += scan_text(added, "cronologia (righe aggiunte)", allowed)
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", action="store_true", help="controlla anche tutta la cronologia git")
    args = parser.parse_args()
    allowed = allowlist()
    problems = check_tree(allowed)
    if args.history:
        problems += check_history(allowed)
    problems = list(dict.fromkeys(problems))
    for p in problems:
        print(f"::error::{p}")
    print(f"Controllo dati personali: {len(problems)} problemi")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
