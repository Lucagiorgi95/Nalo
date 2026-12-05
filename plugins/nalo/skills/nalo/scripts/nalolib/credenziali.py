"""Lettura delle password per SMTP/IMAP: variabile d'ambiente o portachiavi di sistema.

Nalo non salva mai password su file. Ordine di ricerca per il nome `smtp` o `imap`:
1. variabile d'ambiente NALO_SMTP_PASSWORD / NALO_IMAP_PASSWORD;
2. portachiavi di sistema:
   - macOS:   security add-generic-password -s nalo -a smtp -w
   - Linux:   secret-tool store --label="Nalo smtp" service nalo account smtp
   - Windows: cmdkey /generic:nalo:smtp /user:<tua-email> /pass
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

from . import NaloError


def _run(cmd: list[str]) -> str | None:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.rstrip("\n") if out.returncode == 0 and out.stdout else None


def _windows_cred_read(target: str) -> str | None:  # pragma: no cover - solo Windows
    import ctypes
    from ctypes import wintypes

    class CREDENTIAL(ctypes.Structure):
        _fields_ = [
            ("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
            ("Comment", wintypes.LPWSTR), ("LastWritten", wintypes.FILETIME),
            ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
            ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
            ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR),
        ]

    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    cred_read = advapi32.CredReadW
    cred_read.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                          ctypes.POINTER(ctypes.POINTER(CREDENTIAL))]
    cred_read.restype = wintypes.BOOL
    cred_free = advapi32.CredFree
    cred_free.argtypes = [ctypes.c_void_p]
    ptr = ctypes.POINTER(CREDENTIAL)()
    if not cred_read(target, 1, 0, ctypes.byref(ptr)):  # 1 = CRED_TYPE_GENERIC
        return None
    try:
        blob = ctypes.string_at(ptr.contents.CredentialBlob, ptr.contents.CredentialBlobSize)
    finally:
        cred_free(ptr)
    try:
        return blob.decode("utf-16-le")  # formato usato da cmdkey
    except UnicodeDecodeError:
        return blob.decode("utf-8", "replace")


def get_secret(nome: str) -> str:
    env = os.environ.get(f"NALO_{nome.upper()}_PASSWORD")
    if env:
        return env
    value: str | None = None
    if sys.platform == "darwin":
        value = _run(["security", "find-generic-password", "-s", "nalo", "-a", nome, "-w"])
    elif os.name == "nt":
        value = _windows_cred_read(f"nalo:{nome}")
    elif shutil.which("secret-tool"):
        value = _run(["secret-tool", "lookup", "service", "nalo", "account", nome])
    if value:
        return value
    raise NaloError(
        f"Password '{nome}' non trovata. Imposta NALO_{nome.upper()}_PASSWORD oppure salvala nel "
        f"portachiavi (vedi references/email.md). Usa una password per app, non quella principale."
    )
