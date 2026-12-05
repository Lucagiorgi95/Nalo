"""Caricamento e validazione del catalogo dei broker.

La libreria standard non ha un validatore JSON Schema: qui c'è un validatore
minimo per le sole parole chiave usate da catalogo.schema.json, più i
controlli semantici che lo schema non può esprimere.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from . import NaloError
from .util import DATA_DIR, nalo_home, today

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
        try:
            verifica = date.fromisoformat(b["ultima_verifica"])
        except ValueError:
            errors.append(f"{where}: ultima_verifica non è una data valida")
            continue
        if verifica > oggi:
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


def require_usable(broker: dict) -> None:
    """Blocca l'invio verso broker non verificati (requisito di sicurezza)."""
    if not broker["verificato"]:
        raise NaloError(
            f"Il broker {broker['id']!r} non è verificato: nessuna fonte ufficiale "
            "confermata per il contatto. Invio bloccato."
        )
