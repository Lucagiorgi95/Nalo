"""Macchina a stati delle pratiche."""
from __future__ import annotations

from . import NaloError

STATI = (
    "da_inviare",
    "inviata",
    "in_attesa",
    "info_richieste",
    "completata",
    "rifiutata",
    "scaduta",
    "reclamo_pronto",
    "ricomparso",
)

TRANSIZIONI: dict[str, frozenset[str]] = {
    "da_inviare": frozenset({"inviata"}),
    "inviata": frozenset({"in_attesa", "info_richieste", "completata", "rifiutata", "scaduta"}),
    "in_attesa": frozenset({"info_richieste", "completata", "rifiutata", "scaduta"}),
    "info_richieste": frozenset({"in_attesa", "completata", "rifiutata", "scaduta"}),
    "scaduta": frozenset({"in_attesa", "info_richieste", "completata", "rifiutata", "reclamo_pronto"}),
    "rifiutata": frozenset({"completata", "reclamo_pronto"}),
    "reclamo_pronto": frozenset({"completata"}),
    "completata": frozenset({"ricomparso"}),
    "ricomparso": frozenset(),
}

# Stati in cui il titolare deve ancora rispondere: la scadenza corre.
IN_CORSO = frozenset({"inviata", "in_attesa"})

# Una pratica in questi stati impedisce di aprirne un'altra uguale.
BLOCCANO_DUPLICATI = frozenset(STATI) - {"ricomparso"}

# Prove che rendono ammissibile lo stato "completata".
PROVE_DI_COMPLETAMENTO = frozenset({"risposta_conferma", "ricontrollo_assente"})


def check_transition(da: str, a: str) -> None:
    if a not in STATI:
        raise NaloError(f"Stato sconosciuto: {a}")
    if a not in TRANSIZIONI[da]:
        raise NaloError(f"Transizione non ammessa: {da} → {a}")
