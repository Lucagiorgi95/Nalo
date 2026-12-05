"""Caricamento e validazione del catalogo dei broker.

La libreria standard non ha un validatore JSON Schema: qui c'è un validatore
minimo per le sole parole chiave usate da catalogo.schema.json, più i
controlli semantici che lo schema non può esprimere.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from . import NaloError
from .util import DATA_DIR, domain_matches, host_of, nalo_home, today

SCHEMA_PATH = DATA_DIR / "catalogo.schema.json"
CATALOG_PATH = DATA_DIR / "catalogo.json"
EMAIL_RE = re.compile(r"^[^@\s]+@([a-z0-9-]+\.)+[a-z]{2,}$", re.I)

_TYPES = {
    "object": dict, "array": list, "string": str, "integer": int, "boolean": bool,
}


def _validate(value: Any, schema: dict, root: dict, path: str, errors: list[str]) -> None:
    if "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/"):
            raise ValueError(f"$ref non supportato: {ref}")
        target = root
        for part in ref[2:].split("/"):
            target = target[part]
        _validate(value, target, root, path, errors)
        return
    expected = schema.get("type")
    if expected:
        py_type = _TYPES[expected]
        ok = isinstance(value, py_type) and not (expected == "integer" and isinstance(value, bool))
        if not ok:
            errors.append(f"{path}: atteso {expected}")
            return
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: valore {value!r} non ammesso")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            errors.append(f"{path}: stringa troppo corta")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path}: formato non valido ({value!r})")
    if isinstance(value, int) and "minimum" in schema and value < schema["minimum"]:
        errors.append(f"{path}: minimo {schema['minimum']}")
    if isinstance(value, list):
        if schema.get("uniqueItems") and len({json.dumps(v, sort_keys=True) for v in value}) != len(value):
            errors.append(f"{path}: elementi duplicati")
        for i, item in enumerate(value):
            _validate(item, schema.get("items", {}), root, f"{path}[{i}]", errors)
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: manca il campo {key!r}")
        props = schema.get("properties", {})
        for key, item in value.items():
            if key in props:
                _validate(item, props[key], root, f"{path}.{key}", errors)
            elif schema.get("additionalProperties") is False:
                errors.append(f"{path}: campo non previsto {key!r}")


def load_schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def validate_catalog(data: Any, oggi: date | None = None) -> list[str]:
    """Restituisce l'elenco degli errori (vuoto se il catalogo è valido)."""
    schema = load_schema()
    errors: list[str] = []
    _validate(data, schema, schema, "$", errors)
    if errors:
        return errors
    oggi = oggi or today()
    seen: set[str] = set()
    for i, b in enumerate(data["broker"]):
        where = f"$.broker[{i}] ({b['id']})"
        if b["id"] in seen:
            errors.append(f"{where}: id duplicato")
        seen.add(b["id"])
        if b["canale"] == "email" and not EMAIL_RE.match(b["contatto"]):
            errors.append(f"{where}: canale email ma contatto non è un indirizzo email")
        if b["canale"] in ("form", "manuale") and not b["contatto"].startswith("https://"):
            errors.append(f"{where}: canale {b['canale']} richiede un URL https nel contatto")
        # Il contatto deve stare su un dominio ufficiale dichiarato: blocca refusi e domini estranei.
        host = b["contatto"].rsplit("@", 1)[-1] if b["canale"] == "email" else host_of(b["contatto"])
        if not any(domain_matches(host, d) for d in domini(b)):
            errors.append(f"{where}: il contatto ({host}) non è sul dominio né su altri_domini")
        if not any(domain_matches(host_of(b["fonte_ufficiale"]), d) for d in domini(b)):
            errors.append(f"{where}: la fonte ufficiale non è sul dominio né su altri_domini")
        try:
            verifica = date.fromisoformat(b["ultima_verifica"])
        except ValueError:
            errors.append(f"{where}: ultima_verifica non è una data valida")
            continue
        # un giorno di tolleranza: la data di verifica è in ora locale, la CI gira in UTC
        if verifica > oggi + timedelta(days=1):
            errors.append(f"{where}: ultima_verifica nel futuro")
        if "nome" not in b["dati_richiesti"]:
            errors.append(f"{where}: dati_richiesti deve includere 'nome'")
    return errors


def _load_file(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"versione": 1, "broker": []}
    except json.JSONDecodeError as exc:
        raise NaloError(f"{path}: JSON non valido ({exc})") from exc
    errors = validate_catalog(data)
    if errors:
        raise NaloError(f"{path}: catalogo non valido:\n  " + "\n  ".join(errors))
    return data


def personal_catalog_path() -> Path:
    return nalo_home() / "catalogo_personale.json"


def load_catalog() -> dict[str, dict]:
    """Catalogo ufficiale + catalogo personale (~/.nalo). Gli id personali
    non possono sovrascrivere quelli ufficiali."""
    brokers: dict[str, dict] = {}
    for b in _load_file(CATALOG_PATH)["broker"]:
        brokers[b["id"]] = {**b, "origine": "catalogo"}
    for b in _load_file(personal_catalog_path())["broker"]:
        if b["id"] in brokers:
            raise NaloError(f"Il catalogo personale ridefinisce l'id ufficiale {b['id']!r}")
        brokers[b["id"]] = {**b, "origine": "personale"}
    return brokers


def get_broker(broker_id: str) -> dict:
    brokers = load_catalog()
    if broker_id not in brokers:
        raise NaloError(f"Broker sconosciuto: {broker_id!r}")
    return brokers[broker_id]


def domini(broker: dict) -> list[str]:
    """Dominio principale più gli altri domini ufficiali del titolare."""
    return [broker["dominio"], *broker.get("altri_domini", [])]


def save_personal_entry(entry: dict) -> dict:
    """Aggiunge o sostituisce una voce del catalogo personale, validando tutto il file."""
    from .util import private_write
    path = personal_catalog_path()
    data = _load_file(path)
    ufficiali = {b["id"] for b in _load_file(CATALOG_PATH)["broker"]}
    if entry["id"] in ufficiali:
        raise NaloError(f"L'id {entry['id']!r} esiste nel catalogo ufficiale: scegline un altro")
    data["broker"] = [b for b in data["broker"] if b["id"] != entry["id"]] + [entry]
    errors = validate_catalog(data)
    if errors:
        raise NaloError("Voce non valida:\n  " + "\n  ".join(errors))
    private_write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return entry


def remove_personal_entry(broker_id: str) -> None:
    from .util import private_write
    path = personal_catalog_path()
    data = _load_file(path)
    rest = [b for b in data["broker"] if b["id"] != broker_id]
    if len(rest) == len(data["broker"]):
        raise NaloError(f"Nessuna voce personale con id {broker_id!r}")
    data["broker"] = rest
    private_write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def coverage_markdown(brokers: dict[str, dict]) -> str:
    """Tabella di copertura del catalogo ufficiale (references/catalogo.md)."""
    ufficiali = [b for b in brokers.values() if b.get("origine", "catalogo") == "catalogo"]
    ver = [b for b in ufficiali if b["verificato"]]
    paesi: dict[str, int] = {}
    for b in ver:
        paesi[b["paese"]] = paesi.get(b["paese"], 0) + 1
    righe = [
        "# Catalogo dei broker: copertura", "",
        "> File generato da `nalo.py catalogo copertura`: non modificarlo a mano.", "",
        f"Voci totali: {len(ufficiali)}. Verificate e utilizzabili: {len(ver)}. "
        f"Non verificate (invio bloccato): {len(ufficiali) - len(ver)}.", "",
        "Verificate per paese del titolare: "
        + ", ".join(f"{k} {v}" for k, v in sorted(paesi.items())) + " (ZZ = paese non indicato dal titolare).", "",
        "Una voce è verificata solo se il contatto compare alla lettera sulla fonte ufficiale indicata.",
        "Canale `form` o `manuale`: Nalo prepara una checklist, l'invio lo fai tu.", "",
        "| Id | Titolare | Paese | Categoria | Canale | Ricontrollo | Verificata il | Stato |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for b in sorted(ufficiali, key=lambda x: (not x["verificato"], x["paese"], x["id"])):
        stato = "verificata" if b["verificato"] else "**da verificare**"
        righe.append(f"| `{b['id']}` | {b['nome']} | {b['paese']} | {b['categoria']} | {b['canale']} | "
                     f"{b['tipo_ricontrollo']} | {b['ultima_verifica']} | {stato} |")
    da_fare = [b for b in ufficiali if not b["verificato"]]
    if da_fare:
        righe += ["", "## Da verificare", ""]
        righe += [f"- `{b['id']}`: {b.get('note', '')}" for b in da_fare]
    return "\n".join(righe) + "\n"


def require_usable(broker: dict) -> None:
    """Blocca l'invio verso broker non verificati (requisito di sicurezza)."""
    if not broker["verificato"]:
        raise NaloError(
            f"Il broker {broker['id']!r} non è verificato: nessuna fonte ufficiale "
            "confermata per il contatto. Invio bloccato."
        )
