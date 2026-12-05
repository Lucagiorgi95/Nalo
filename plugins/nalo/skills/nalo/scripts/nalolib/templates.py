"""Compilazione deterministica dei modelli di richiesta."""
from __future__ import annotations

from string import Template

from . import NaloError
from .util import TEMPLATES_DIR

TIPI_RICHIESTA = ("cancellazione", "accesso", "opposizione")
LINGUE = ("it", "en")

# Etichette dei dati identificativi, per lingua.
ETICHETTE = {
    "it": {"nome": "Nome e cognome", "email": "Email", "telefono": "Telefono", "citta": "Città",
           "indirizzo": "Indirizzo", "data_nascita": "Data di nascita",
           "url_esposizione": "Pagine in cui compaiono i miei dati"},
    "en": {"nome": "Full name", "email": "Email", "telefono": "Phone", "citta": "City",
           "indirizzo": "Address", "data_nascita": "Date of birth",
           "url_esposizione": "Pages where my data appear"},
}


def identificativi(profilo: dict, campi: list[str], lingua: str, esposizioni: list[str]) -> str:
    """Solo i campi richiesti dal broker (minimizzazione). Mai CF o documenti."""
    righe = []
    for campo in campi:
        if campo == "url_esposizione":
            valori = esposizioni
        elif campo == "nome":
            valori = [profilo["nome"], *profilo.get("varianti", [])]
        else:
            raw = profilo.get(campo)
            valori = raw if isinstance(raw, list) else ([raw] if raw else [])
        if valori:
            righe.append(f"- {ETICHETTE[lingua][campo]}: {', '.join(valori)}")
    return "\n".join(righe)


def render(nome_modello: str, lingua: str, variabili: dict[str, str]) -> tuple[str, str]:
    """Restituisce (oggetto, corpo). Una variabile mancante è un errore."""
    if lingua not in LINGUE:
        raise NaloError(f"Lingua non supportata: {lingua}")
    path = TEMPLATES_DIR / f"{nome_modello}.{lingua}.txt"
    if not path.exists():
        raise NaloError(f"Modello inesistente: {path.name}")
    try:
        text = Template(path.read_text(encoding="utf-8")).substitute(variabili)
    except KeyError as exc:
        raise NaloError(f"Variabile mancante nel modello {path.name}: {exc}") from exc
    first, _, body = text.partition("\n")
    prefix = "Oggetto:" if lingua == "it" else "Subject:"
    if not first.startswith(prefix):
        raise NaloError(f"{path.name}: la prima riga deve iniziare con {prefix!r}")
    return first[len(prefix):].strip(), body.strip() + "\n"


def render_markdown(nome_modello: str, variabili: dict[str, str]) -> str:
    path = TEMPLATES_DIR / nome_modello
    try:
        return Template(path.read_text(encoding="utf-8")).substitute(variabili)
    except KeyError as exc:
        raise NaloError(f"Variabile mancante nel modello {path.name}: {exc}") from exc
