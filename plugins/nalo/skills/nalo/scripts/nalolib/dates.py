"""Calcolo delle scadenze.

Termini dell'art. 12 par. 3 GDPR (un mese, prorogabile di due mesi) calcolati
secondo il Regolamento (CEE, Euratom) n. 1182/71 sui termini:
- art. 3 par. 2 lett. c): un termine in mesi scade nel giorno del mese finale
  con la stessa data del giorno da cui decorre; se quel giorno non esiste
  (es. 31 gennaio + 1 mese) scade l'ultimo giorno del mese;
- art. 3 par. 4: se l'ultimo giorno cade di sabato, domenica o festivo, il
  termine scade alla fine del giorno lavorativo successivo.

Festivi: si applicano quelli nazionali italiani (incluso il lunedì
dell'Angelo) a qualunque titolare. Per un titolare di un altro paese questo
può solo posticipare la scadenza calcolata, mai anticiparla: il sollecito non
parte mai prima del termine legale, al massimo qualche giorno dopo.
"""
from __future__ import annotations

import calendar
from datetime import date, timedelta

# Giorni dopo la chiusura di una pratica per il ricontrollo (decisione D3).
INTERVALLO_RICONTROLLO = {"ricerca_persone": 60, "broker": 90}

# Giorni concessi dopo un sollecito prima di proporre il reclamo.
GIORNI_DOPO_SOLLECITO = 15


def add_months(d: date, months: int) -> date:
    """Somma mesi di calendario; se il giorno non esiste usa l'ultimo del mese."""
    index = d.month - 1 + months
    year, month = d.year + index // 12, index % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


_FESTIVI_FISSI = {(1, 1), (1, 6), (4, 25), (5, 1), (6, 2), (8, 15), (11, 1), (12, 8), (12, 25), (12, 26)}


def pasqua(year: int) -> date:
    """Domenica di Pasqua (algoritmo gregoriano anonimo)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return date(year, month, day)


def is_festivo(d: date) -> bool:
    return (d.month, d.day) in _FESTIVI_FISSI or d == pasqua(d.year) + timedelta(days=1)


def next_working_day(d: date) -> date:
    while d.weekday() >= 5 or is_festivo(d):  # 5 = sabato, 6 = domenica
        d += timedelta(days=1)
    return d


def scadenza_risposta(ricezione: date, proroga: bool = False) -> date:
    """Scadenza per la risposta del titolare (art. 12 par. 3 GDPR).

    Con proroga i mesi sono tre dal ricevimento: è il calcolo più favorevole
    al titolare (31/1 + 3 mesi = 30/4, mentre 28/2 + 2 mesi = 28/4), quindi il
    sollecito non parte mai prima del dovuto.
    """
    return next_working_day(add_months(ricezione, 3 if proroga else 1))


def proroga_ammessa(ricezione: date, comunicata_il: date) -> bool:
    """La proroga vale solo se comunicata entro il primo mese (art. 12 par. 3)."""
    return comunicata_il <= scadenza_risposta(ricezione)


def scadenza_sollecito(sollecito_il: date) -> date:
    return next_working_day(sollecito_il + timedelta(days=GIORNI_DOPO_SOLLECITO))


def data_ricontrollo(da: date, tipo_ricontrollo: str) -> date:
    return da + timedelta(days=INTERVALLO_RICONTROLLO[tipo_ricontrollo])
