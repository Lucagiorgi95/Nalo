"""Archivio SQLite locale e logica delle pratiche."""
from __future__ import annotations

import hashlib
import json
import secrets
import shutil
import sqlite3
import time
from datetime import date
from pathlib import Path

from . import NaloError
from . import dates
from .catalog import domini, get_broker, load_catalog, require_usable
from .mail import build_eml
from .states import (BLOCCANO_DUPLICATI, IN_CORSO, PROVE_DI_COMPLETAMENTO, check_transition)
from .templates import TIPI_RICHIESTA, identificativi, render, render_markdown
from .util import (domain_matches, ensure_private_dir, host_of, mask_email, mask_name, mask_phone,
                   mask_url, nalo_home, normalize_url, private_write, sha256_file, today)

SCHEMA_VERSION = 1
TOKEN_TTL_SECONDS = 30 * 60
FRASE_WIPE = "CANCELLA TUTTO"

SCHEMA = """
CREATE TABLE IF NOT EXISTS profilo (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    dati TEXT NOT NULL,
    aggiornato_il TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS esposizioni (
    id INTEGER PRIMARY KEY,
    broker_id TEXT,
    url TEXT NOT NULL UNIQUE,
    trovata_il TEXT NOT NULL,
    ultimo_controllo TEXT NOT NULL,
    presente INTEGER NOT NULL DEFAULT 1,
    note TEXT
);
CREATE TABLE IF NOT EXISTS pratiche (
    id INTEGER PRIMARY KEY,
    broker_id TEXT NOT NULL,
    tipo TEXT NOT NULL,
    stato TEXT NOT NULL,
    lingua TEXT NOT NULL,
    creata_il TEXT NOT NULL,
    inviata_il TEXT,
    scadenza TEXT,
    proroga INTEGER NOT NULL DEFAULT 0,
    sollecito_il TEXT,
    scadenza_sollecito TEXT,
    completata_il TEXT,
    ricontrollo_il TEXT,
    parent_id INTEGER REFERENCES pratiche(id),
    esposizione_id INTEGER REFERENCES esposizioni(id)
);
CREATE TABLE IF NOT EXISTS messaggi (
    id INTEGER PRIMARY KEY,
    pratica_id INTEGER NOT NULL REFERENCES pratiche(id),
    tipo TEXT NOT NULL,
    destinatario TEXT NOT NULL,
    oggetto TEXT NOT NULL,
    corpo TEXT NOT NULL,
    stato TEXT NOT NULL,
    creato_il TEXT NOT NULL,
    file TEXT,
    inviato_il TEXT
);
CREATE TABLE IF NOT EXISTS eventi (
    id INTEGER PRIMARY KEY,
    pratica_id INTEGER NOT NULL REFERENCES pratiche(id),
    data TEXT NOT NULL,
    tipo TEXT NOT NULL,
    da_stato TEXT,
    a_stato TEXT,
    dettaglio TEXT
);
CREATE TABLE IF NOT EXISTS prove (
    id INTEGER PRIMARY KEY,
    pratica_id INTEGER REFERENCES pratiche(id),
    esposizione_id INTEGER REFERENCES esposizioni(id),
    tipo TEXT NOT NULL,
    data TEXT NOT NULL,
    url TEXT,
    file TEXT,
    sha256 TEXT,
    note TEXT
);
CREATE TABLE IF NOT EXISTS conferme (
    token TEXT PRIMARY KEY,
    messaggi TEXT NOT NULL,
    digest TEXT NOT NULL,
    scade REAL NOT NULL,
    usato INTEGER NOT NULL DEFAULT 0
);
"""

# Classificazione di una risposta → stato di destinazione.
CLASSI_RISPOSTA = {
    "confermata": "completata",
    "rifiutata": "rifiutata",
    "info_richieste": "info_richieste",
    "verifica_link": "in_attesa",
    "presa_in_carico": "in_attesa",
    "proroga": "in_attesa",
}

STATI_MESSAGGIO = ("bozza", "pronto", "inviato")


def riferimento(pratica_id: int) -> str:
    return f"NALO-{pratica_id:05d}"


class Store:
    def __init__(self, home: Path | None = None) -> None:
        self.home = ensure_private_dir(home or nalo_home())
        self.db_path = self.home / "nalo.db"
        if not self.db_path.exists():
            private_write(self.db_path, b"")
        self.db = sqlite3.connect(self.db_path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)
        self.db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        self.db.commit()

    def close(self) -> None:
        self.db.close()

    # --- profilo -------------------------------------------------------------

    def set_profile(self, dati: dict) -> dict:
        if not dati.get("nome"):
            raise NaloError("Il profilo richiede almeno il nome")
        if not dati.get("email"):
            raise NaloError("Il profilo richiede almeno un'email (serve come mittente)")
        vietati = {"codice_fiscale", "documento", "data_nascita"} & set(dati)
        if vietati:
            raise NaloError(f"Campi non raccolti per minimizzazione: {sorted(vietati)}")
        self.db.execute(
            "INSERT INTO profilo (id, dati, aggiornato_il) VALUES (1, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET dati = excluded.dati, aggiornato_il = excluded.aggiornato_il",
            (json.dumps(dati, ensure_ascii=False), today().isoformat()),
        )
        self.db.commit()
        return dati

    def get_profile(self) -> dict:
        row = self.db.execute("SELECT dati FROM profilo WHERE id = 1").fetchone()
        if not row:
            raise NaloError("Profilo assente: esegui prima `setup`")
        return json.loads(row["dati"])

    @staticmethod
    def mask_profile(p: dict) -> dict:
        return {
            "nome": mask_name(p["nome"]),
            "varianti": [mask_name(v) for v in p.get("varianti", [])],
            "email": [mask_email(e) for e in p.get("email", [])],
            "telefono": [mask_phone(t) for t in p.get("telefono", [])],
            "citta": [c[:1] + "***" for c in p.get("citta", [])],
            "paese": p.get("paese"),
            "lingua": p.get("lingua"),
        }

    # --- esposizioni ---------------------------------------------------------

    def add_exposure(self, url: str, broker_id: str | None = None, note: str | None = None,
                     data: date | None = None) -> dict:
        try:
            norm = normalize_url(url)
        except ValueError as exc:
            raise NaloError(str(exc)) from exc
        data = data or today()
        if broker_id is None:
            host = host_of(norm)
            for b in load_catalog().values():
                if any(domain_matches(host, d) for d in domini(b)):
                    broker_id = b["id"]
                    break
        elif broker_id not in load_catalog():
            raise NaloError(f"Broker sconosciuto: {broker_id!r}")
        existing = self.db.execute("SELECT * FROM esposizioni WHERE url = ?", (norm,)).fetchone()
        if existing:
            self.db.execute("UPDATE esposizioni SET ultimo_controllo = ?, presente = 1 WHERE id = ?",
                            (data.isoformat(), existing["id"]))
            self.db.commit()
            return {**dict(existing), "duplicata": True}
        cur = self.db.execute(
            "INSERT INTO esposizioni (broker_id, url, trovata_il, ultimo_controllo, note) VALUES (?, ?, ?, ?, ?)",
            (broker_id, norm, data.isoformat(), data.isoformat(), note),
        )
        self.db.execute("INSERT INTO prove (esposizione_id, tipo, data, url) VALUES (?, 'esposizione', ?, ?)",
                        (cur.lastrowid, data.isoformat(), norm))
        self.db.commit()
        row = self.db.execute("SELECT * FROM esposizioni WHERE id = ?", (cur.lastrowid,)).fetchone()
        return {**dict(row), "duplicata": False}

    def exposures(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM esposizioni ORDER BY id")]

    # --- pratiche ------------------------------------------------------------

    def case(self, pratica_id: int) -> dict:
        row = self.db.execute("SELECT * FROM pratiche WHERE id = ?", (pratica_id,)).fetchone()
        if not row:
            raise NaloError(f"Pratica inesistente: {pratica_id}")
        return dict(row)

    def cases(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM pratiche ORDER BY id")]

    def _event(self, pratica_id: int, tipo: str, data: date, da: str | None = None,
               a: str | None = None, dettaglio: str | None = None) -> None:
        self.db.execute(
            "INSERT INTO eventi (pratica_id, data, tipo, da_stato, a_stato, dettaglio) VALUES (?, ?, ?, ?, ?, ?)",
            (pratica_id, data.isoformat(), tipo, da, a, dettaglio),
        )

    def _set_state(self, pratica_id: int, nuovo: str, data: date, motivo: str) -> None:
        pratica = self.case(pratica_id)
        attuale = pratica["stato"]
        if attuale == nuovo:
            self._event(pratica_id, motivo, data, attuale, nuovo)
            return
        check_transition(attuale, nuovo)
        extra = {}
        if nuovo == "completata":
            prove = {r["tipo"] for r in self.db.execute(
                "SELECT tipo FROM prove WHERE pratica_id = ?", (pratica_id,))}
            if not prove & PROVE_DI_COMPLETAMENTO:
                raise NaloError("Una pratica è completata solo con una prova: risposta di conferma "
                                "salvata o ricontrollo con esito 'assente'")
            broker = get_broker(pratica["broker_id"])
            extra = {"completata_il": data.isoformat(),
                     "ricontrollo_il": dates.data_ricontrollo(data, broker["tipo_ricontrollo"]).isoformat()}
        sets = ", ".join(["stato = ?"] + [f"{k} = ?" for k in extra])
        self.db.execute(f"UPDATE pratiche SET {sets} WHERE id = ?", (nuovo, *extra.values(), pratica_id))
        self._event(pratica_id, motivo, data, attuale, nuovo)

    def create_case(self, broker_id: str, tipo: str = "cancellazione", lingua: str | None = None,
                    esposizione_id: int | None = None, parent_id: int | None = None) -> dict:
        if tipo not in TIPI_RICHIESTA:
            raise NaloError(f"Tipo di richiesta non valido: {tipo} (ammessi: {', '.join(TIPI_RICHIESTA)})")
        broker = get_broker(broker_id)
        require_usable(broker)
        profilo = self.get_profile()
        dup = self.db.execute(
            f"SELECT id, stato FROM pratiche WHERE broker_id = ? AND tipo = ? AND stato IN "
            f"({','.join('?' * len(BLOCCANO_DUPLICATI))})",
            (broker_id, tipo, *sorted(BLOCCANO_DUPLICATI)),
        ).fetchone()
        if dup:
            raise NaloError(f"Esiste già la pratica {dup['id']} ({dup['stato']}) per {broker_id}/{tipo}")
        if esposizione_id is not None:
            self._exposure(esposizione_id)
        lingua = lingua or ("it" if broker["paese"] == "IT" else "en")
        oggi = today()
        cur = self.db.execute(
            "INSERT INTO pratiche (broker_id, tipo, stato, lingua, creata_il, parent_id, esposizione_id) "
            "VALUES (?, ?, 'da_inviare', ?, ?, ?, ?)",
            (broker_id, tipo, lingua, oggi.isoformat(), parent_id, esposizione_id),
        )
        pid = cur.lastrowid
        self._event(pid, "creata", oggi, None, "da_inviare",
                    f"collegata alla pratica {parent_id}" if parent_id else None)
        oggetto, corpo = render(tipo, lingua, self._vars(pid, broker, profilo, lingua))
        tipo_msg = "richiesta" if broker["canale"] == "email" else "manuale"
        self._add_message(pid, tipo_msg, broker["contatto"], oggetto, corpo, oggi)
        self.db.commit()
        out = self.case(pid)
        if tipo == "cancellazione" and broker.get("limitazioni"):
            out["avviso"] = ("Il titolare dichiara limiti alla cancellazione: " + broker["limitazioni"]
                             + " Valuta con l'utente se usare invece una richiesta di accesso o di opposizione.")
        if broker.get("note"):
            out["note_broker"] = broker["note"]
        return out

    def _exposure(self, esposizione_id: int) -> dict:
        row = self.db.execute("SELECT * FROM esposizioni WHERE id = ?", (esposizione_id,)).fetchone()
        if not row:
            raise NaloError(f"Esposizione inesistente: {esposizione_id}")
        return dict(row)

    def _vars(self, pid: int, broker: dict, profilo: dict, lingua: str) -> dict[str, str]:
        urls = [r["url"] for r in self.db.execute(
            "SELECT e.url FROM esposizioni e WHERE e.broker_id = ? AND e.presente = 1 "
            "UNION SELECT e.url FROM esposizioni e JOIN pratiche p ON p.esposizione_id = e.id WHERE p.id = ?",
            (broker["id"], pid))]
        return {
            "riferimento": riferimento(pid),
            "broker_nome": broker["nome"],
            "identificativi": identificativi(profilo, broker["dati_richiesti"], lingua, urls),
            "nome": profilo["nome"],
            "data": today().isoformat(),
        }

    # --- messaggi ------------------------------------------------------------

    def _add_message(self, pid: int, tipo: str, dest: str, oggetto: str, corpo: str, data: date) -> int:
        cur = self.db.execute(
            "INSERT INTO messaggi (pratica_id, tipo, destinatario, oggetto, corpo, stato, creato_il) "
            "VALUES (?, ?, ?, ?, ?, 'bozza', ?)",
            (pid, tipo, dest, oggetto, corpo, data.isoformat()),
        )
        self._event(pid, f"messaggio_{tipo}_bozza", data, dettaglio=f"messaggio {cur.lastrowid}")
        return cur.lastrowid

    def add_custom_message(self, pid: int, oggetto: str, corpo: str) -> dict:
        """Messaggio libero (es. risposta a una richiesta di informazioni)."""
        pratica = self.case(pid)
        broker = get_broker(pratica["broker_id"])
        require_usable(broker)
        if pratica["stato"] == "da_inviare":
            raise NaloError("La pratica non è ancora stata inviata: usa la bozza della richiesta")
        mid = self._add_message(pid, "libero", broker["contatto"], oggetto, corpo, today())
        self.db.commit()
        return self.message(mid)

    def edit_message(self, mid: int, corpo: str, oggetto: str | None = None) -> dict:
        """Modifica una bozza prima dell'anteprima (es. frasi non vere per quel titolare)."""
        m = self.message(mid)
        if m["stato"] != "bozza":
            raise NaloError(f"Si modificano solo le bozze (messaggio {mid}: {m['stato']})")
        if not corpo.strip():
            raise NaloError("Il testo non può essere vuoto")
        self.db.execute("UPDATE messaggi SET corpo = ?, oggetto = ? WHERE id = ?",
                        (corpo if corpo.endswith("\n") else corpo + "\n", oggetto or m["oggetto"], mid))
        self._event(m["pratica_id"], "bozza_modificata", today(), dettaglio=f"messaggio {mid}")
        self.db.commit()
        return self.message(mid)

    def sendable(self, ids: list[int]) -> list[dict]:
        """Messaggi pronti per l'invio SMTP: confermati, con .eml, verso broker verificati."""
        out = []
        for mid in ids:
            m = self.message(mid)
            if m["stato"] != "pronto" or m["tipo"] == "manuale" or not m["file"]:
                raise NaloError(f"Il messaggio {mid} non è un'email confermata pronta all'invio")
            require_usable(get_broker(self.case(m["pratica_id"])["broker_id"]))
            if not Path(m["file"]).exists():
                raise NaloError(f"File mancante: {m['file']}")
            out.append(m)
        return out

    def send_smtp(self, ids: list[int]) -> list[dict]:
        from .mailio import smtp_send
        msgs = self.sendable(ids)
        smtp_send([Path(m["file"]) for m in msgs], self.get_profile()["email"][0])
        return [self.mark_sent(m["id"]) for m in msgs]

    def fetch_inbox(self, since: date) -> list[dict]:
        """Scarica le email dei broker con pratiche aperte e le collega alle pratiche.
        Le email salvate sono dati non fidati: vanno analizzate con analyze_eml."""
        from .mailio import REF_RE, imap_fetch, save_raw
        catalogo = load_catalog()
        aperte = [p for p in self.cases() if p["stato"] not in ("da_inviare", "completata", "ricomparso")]
        dest = ensure_private_dir(self.home / "inbox")
        trovate = []
        for item in imap_fetch(since, self.get_profile()["email"][0]):
            dominio = item["mittente"].rsplit("@", 1)[-1]
            ref = REF_RE.search(item["oggetto"])
            candidate = [p for p in aperte if ref and p["id"] == int(ref.group(1))]
            if not candidate:
                candidate = [p for p in aperte
                             if any(domain_matches(dominio, d) for d in domini(catalogo[p["broker_id"]]))]
            if not candidate:
                continue  # email non legata a pratiche: non viene salvata
            path = save_raw(dest, item)
            trovate.append({"file": str(path), "mittente": item["mittente"], "oggetto": item["oggetto"],
                            "data": item["data"], "pratiche_candidate": [p["id"] for p in candidate],
                            "riferimento_in_oggetto": bool(ref)})
        return trovate

    def message(self, mid: int) -> dict:
        row = self.db.execute("SELECT * FROM messaggi WHERE id = ?", (mid,)).fetchone()
        if not row:
            raise NaloError(f"Messaggio inesistente: {mid}")
        return dict(row)

    def messages(self, stato: str | None = None) -> list[dict]:
        if stato:
            rows = self.db.execute("SELECT * FROM messaggi WHERE stato = ? ORDER BY id", (stato,))
        else:
            rows = self.db.execute("SELECT * FROM messaggi ORDER BY id")
        return [dict(r) for r in rows]

    @staticmethod
    def _digest(msgs: list[dict]) -> str:
        canon = json.dumps([[m["id"], m["destinatario"], m["oggetto"], m["corpo"]] for m in msgs],
                           ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(canon.encode("utf-8")).hexdigest()

    def preview(self, ids: list[int] | None = None) -> dict:
        """Mostra destinatari e testo e rilascia un token monouso legato al contenuto."""
        msgs = [self.message(i) for i in ids] if ids else self.messages("bozza")
        if not msgs:
            raise NaloError("Nessuna bozza da confermare")
        for m in msgs:
            if m["stato"] != "bozza":
                raise NaloError(f"Il messaggio {m['id']} non è una bozza ({m['stato']})")
            require_usable(get_broker(self.case(m["pratica_id"])["broker_id"]))
        token = secrets.token_hex(4).upper()
        self.db.execute("INSERT INTO conferme (token, messaggi, digest, scade) VALUES (?, ?, ?, ?)",
                        (token, json.dumps([m["id"] for m in msgs]), self._digest(msgs),
                         time.time() + TOKEN_TTL_SECONDS))
        self.db.commit()
        return {"token": token, "scade_tra_minuti": TOKEN_TTL_SECONDS // 60, "messaggi": msgs}

    def confirm(self, token: str) -> list[dict]:
        """Con il token corretto prepara i file (.eml o checklist). Non invia nulla."""
        row = self.db.execute("SELECT * FROM conferme WHERE token = ?", (token.strip().upper(),)).fetchone()
        if not row:
            raise NaloError("Token di conferma sconosciuto")
        if row["usato"]:
            raise NaloError("Token già usato")
        if time.time() > row["scade"]:
            raise NaloError("Token scaduto: ripeti l'anteprima")
        msgs = [self.message(i) for i in json.loads(row["messaggi"])]
        if any(m["stato"] != "bozza" for m in msgs) or self._digest(msgs) != row["digest"]:
            raise NaloError("Le bozze sono cambiate dopo l'anteprima: ripeti l'anteprima")
        profilo = self.get_profile()
        mittente = profilo["email"][0]
        out = []
        for m in msgs:
            broker = get_broker(self.case(m["pratica_id"])["broker_id"])
            require_usable(broker)
            ref = riferimento(m["pratica_id"])
            if m["tipo"] == "manuale":
                path = self.home / "uscita" / f"{ref}-m{m['id']}-manuale.md"
                private_write(path, self._manual_checklist(m, broker))
            else:
                path = self.home / "uscita" / f"{ref}-m{m['id']}.eml"
                private_write(path, build_eml(mittente, m["destinatario"], m["oggetto"], m["corpo"], ref))
            self.db.execute("UPDATE messaggi SET stato = 'pronto', file = ? WHERE id = ?", (str(path), m["id"]))
            self._event(m["pratica_id"], "messaggio_pronto", today(), dettaglio=f"messaggio {m['id']}")
            out.append({**m, "stato": "pronto", "file": str(path)})
        self.db.execute("UPDATE conferme SET usato = 1 WHERE token = ?", (row["token"],))
        self.db.commit()
        return out

    @staticmethod
    def _manual_checklist(m: dict, broker: dict) -> str:
        return (
            f"# {broker['nome']}: richiesta da inviare a mano\n\n"
            f"- [ ] Apri {broker['contatto']} (fonte: {broker['fonte_ufficiale']})\n"
            "- [ ] Se c'è un CAPTCHA o un login, completalo tu: Nalo non li aggira\n"
            "- [ ] Inserisci solo i dati richiesti dal modulo; non caricare documenti se non richiesti per legge\n"
            "- [ ] Se serve un testo, incolla quello qui sotto\n"
            "- [ ] Salva la ricevuta e poi registra l'invio con `send --segna-inviato`\n\n"
            f"## Oggetto\n\n{m['oggetto']}\n\n## Testo\n\n{m['corpo']}"
        )

    def mark_sent(self, mid: int, data: date | None = None) -> dict:
        """Registra che l'utente ha inviato il messaggio (dal proprio client o via form)."""
        data = data or today()
        m = self.message(mid)
        if m["stato"] != "pronto":
            raise NaloError(f"Il messaggio {mid} non è pronto (stato: {m['stato']}): serve prima la conferma")
        pid = m["pratica_id"]
        pratica = self.case(pid)
        self.db.execute("UPDATE messaggi SET stato = 'inviato', inviato_il = ? WHERE id = ?",
                        (data.isoformat(), mid))
        if m["tipo"] in ("richiesta", "manuale"):
            self._set_state(pid, "inviata", data, "richiesta_inviata")
            self.db.execute("UPDATE pratiche SET inviata_il = ?, scadenza = ? WHERE id = ?",
                            (data.isoformat(), dates.scadenza_risposta(data).isoformat(), pid))
        elif m["tipo"] == "sollecito":
            self.db.execute("UPDATE pratiche SET sollecito_il = ?, scadenza_sollecito = ? WHERE id = ?",
                            (data.isoformat(), dates.scadenza_sollecito(data).isoformat(), pid))
            self._event(pid, "sollecito_inviato", data)
        elif m["tipo"] == "libero":
            self._event(pid, "messaggio_inviato", data, dettaglio=f"messaggio {mid}")
            if pratica["stato"] == "info_richieste":
                # Le informazioni richieste sono state fornite: il termine riparte.
                self._set_state(pid, "in_attesa", data, "informazioni_fornite")
                self.db.execute("UPDATE pratiche SET scadenza = ?, proroga = 0 WHERE id = ?",
                                (dates.scadenza_risposta(data).isoformat(), pid))
        self.db.commit()
        return self.case(pid)

    # --- risposte ------------------------------------------------------------

    def record_reply(self, pid: int, classe: str, file: Path | None = None, data: date | None = None,
                     note: str | None = None) -> dict:
        if classe not in CLASSI_RISPOSTA:
            raise NaloError(f"Classe non valida: {classe} (ammesse: {', '.join(CLASSI_RISPOSTA)})")
        data = data or today()
        pratica = self.case(pid)
        if pratica["stato"] == "da_inviare":
            raise NaloError("La pratica non risulta inviata: registra prima l'invio")
        if classe == "confermata" and file is None:
            raise NaloError("Una conferma va registrata con il file della risposta (--file) come prova")
        stored, digest = None, None
        if file is not None:
            file = Path(file)
            if not file.is_file():
                raise NaloError(f"File inesistente: {file}")
            digest = sha256_file(file)
            stored = self.home / "prove" / riferimento(pid) / f"{data.isoformat()}-{digest[:12]}{file.suffix}"
            private_write(stored, file.read_bytes())
        tipo_prova = "risposta_conferma" if classe == "confermata" else "risposta"
        self.db.execute(
            "INSERT INTO prove (pratica_id, tipo, data, file, sha256, note) VALUES (?, ?, ?, ?, ?, ?)",
            (pid, tipo_prova, data.isoformat(), str(stored) if stored else None, digest,
             f"{classe}: {note}" if note else classe),
        )
        if classe == "proroga":
            inviata = date.fromisoformat(pratica["inviata_il"])
            if dates.proroga_ammessa(inviata, data):
                self.db.execute("UPDATE pratiche SET proroga = 1, scadenza = ? WHERE id = ?",
                                (dates.scadenza_risposta(inviata, proroga=True).isoformat(), pid))
                self._event(pid, "proroga_comunicata", data)
            else:
                self._event(pid, "proroga_tardiva", data,
                            dettaglio="comunicata oltre il primo mese: non estende il termine")
        self._set_state(pid, CLASSI_RISPOSTA[classe], data, f"risposta_{classe}")
        self.db.commit()
        return self.case(pid)

    # --- scadenze, solleciti, reclami ----------------------------------------

    def refresh(self, oggi: date | None = None) -> list[int]:
        """Porta a 'scaduta' le pratiche con termine superato."""
        oggi = oggi or today()
        scadute = []
        for p in self.cases():
            if p["stato"] in IN_CORSO and p["scadenza"] and date.fromisoformat(p["scadenza"]) < oggi:
                self._set_state(p["id"], "scaduta", oggi, "termine_scaduto")
                scadute.append(p["id"])
        self.db.commit()
        return scadute

    def followup(self, pid: int) -> dict:
        self.refresh()
        pratica = self.case(pid)
        if pratica["stato"] != "scaduta":
            raise NaloError(f"Sollecito possibile solo per pratiche scadute (stato: {pratica['stato']})")
        if pratica["sollecito_il"]:
            raise NaloError("Sollecito già inviato: il passo successivo è `escalate`")
        if self.db.execute("SELECT 1 FROM messaggi WHERE pratica_id = ? AND tipo = 'sollecito' "
                           "AND stato != 'inviato'", (pid,)).fetchone():
            raise NaloError("Esiste già una bozza di sollecito per questa pratica")
        broker = get_broker(pratica["broker_id"])
        require_usable(broker)
        if broker["canale"] != "email":
            raise NaloError("Il broker non ha un canale email: sollecita tramite il suo modulo "
                            f"({broker['contatto']}) e poi usa `escalate`")
        variabili = {
            **self._vars(pid, broker, self.get_profile(), pratica["lingua"]),
            "data_richiesta": pratica["inviata_il"],
            "scadenza": pratica["scadenza"],
            "giorni_sollecito": str(dates.GIORNI_DOPO_SOLLECITO),
        }
        oggetto, corpo = render("sollecito", pratica["lingua"], variabili)
        mid = self._add_message(pid, "sollecito", broker["contatto"], oggetto, corpo, today())
        self.db.commit()
        return self.message(mid)

    def escalate(self, pid: int) -> dict:
        self.refresh()
        oggi = today()
        pratica = self.case(pid)
        broker = get_broker(pratica["broker_id"])
        if pratica["stato"] == "scaduta":
            if broker["canale"] == "email":
                if not pratica["sollecito_il"]:
                    raise NaloError("Prima del reclamo serve un sollecito: usa `followup`")
                if oggi <= date.fromisoformat(pratica["scadenza_sollecito"]):
                    raise NaloError(f"Il sollecito scade il {pratica['scadenza_sollecito']}: attendi")
            esito = (f"Il termine di risposta è scaduto il {pratica['scadenza']}"
                     + (f"; il sollecito del {pratica['sollecito_il']} è rimasto senza esito."
                        if pratica["sollecito_il"] else " senza riscontro."))
        elif pratica["stato"] == "rifiutata":
            esito = "Il titolare ha rifiutato la richiesta; ritengo il rifiuto non motivato o non fondato."
        else:
            raise NaloError(f"Reclamo possibile solo per pratiche scadute o rifiutate (stato: {pratica['stato']})")

        cartella = ensure_private_dir(self.home / "reclami" / riferimento(pid))
        allegati = []
        for m in self.db.execute("SELECT * FROM messaggi WHERE pratica_id = ? AND file IS NOT NULL", (pid,)):
            src = Path(m["file"])
            if src.exists():
                dst = cartella / src.name
                private_write(dst, src.read_bytes())
                allegati.append(f"- {dst.name}: {m['tipo']} del {m['inviato_il'] or m['creato_il']}")
        for pr in self.db.execute("SELECT * FROM prove WHERE pratica_id = ? AND file IS NOT NULL", (pid,)):
            src = Path(pr["file"])
            if src.exists():
                dst = cartella / src.name
                private_write(dst, src.read_bytes())
                allegati.append(f"- {dst.name}: {pr['tipo']} del {pr['data']} (sha256 {pr['sha256'][:16]}…)")
        cronologia = "\n".join(
            f"- {e['data']}: {e['tipo']}" + (f" ({e['da_stato'] or 'nuova'} → {e['a_stato']})" if e["a_stato"] else "")
            for e in self.db.execute("SELECT * FROM eventi WHERE pratica_id = ? ORDER BY id", (pid,))
        )
        profilo = self.get_profile()
        testo = render_markdown("reclamo.it.md", {
            "data": oggi.isoformat(), "nome": profilo["nome"], "broker_nome": broker["nome"],
            "broker_dominio": broker["dominio"], "contatto": broker["contatto"],
            "data_richiesta": pratica["inviata_il"] or "[data]", "richiesta_tipo": pratica["tipo"],
            "riferimento": riferimento(pid), "esito": esito, "cronologia": cronologia,
            "allegati": "\n".join(allegati) or "- [nessun file salvato: aggiungi le prove di invio]",
        })
        path = private_write(cartella / "reclamo.md", testo)
        self._set_state(pid, "reclamo_pronto", oggi, "reclamo_preparato")
        self.db.commit()
        return {"pratica": self.case(pid), "reclamo": str(path), "cartella": str(cartella)}

    # --- ricontrollo ---------------------------------------------------------

    def recheck(self, pid: int, esito: str, url: str | None = None, data: date | None = None) -> dict:
        if esito not in ("presente", "assente"):
            raise NaloError("Esito non valido: usa 'presente' o 'assente'")
        data = data or today()
        pratica = self.case(pid)
        if pratica["stato"] in ("da_inviare", "ricomparso"):
            raise NaloError(f"Ricontrollo non applicabile (stato: {pratica['stato']})")
        norm = normalize_url(url) if url else None
        self.db.execute("INSERT INTO prove (pratica_id, tipo, data, url) VALUES (?, ?, ?, ?)",
                        (pid, f"ricontrollo_{esito}", data.isoformat(), norm))
        if pratica["esposizione_id"]:
            self.db.execute("UPDATE esposizioni SET presente = ?, ultimo_controllo = ? WHERE id = ?",
                            (1 if esito == "presente" else 0, data.isoformat(), pratica["esposizione_id"]))
        risultato: dict = {}
        if esito == "assente":
            if pratica["stato"] == "completata":
                broker = get_broker(pratica["broker_id"])
                self.db.execute("UPDATE pratiche SET ricontrollo_il = ? WHERE id = ?",
                                (dates.data_ricontrollo(data, broker["tipo_ricontrollo"]).isoformat(), pid))
                self._event(pid, "ricontrollo_assente", data)
            else:
                self._set_state(pid, "completata", data, "ricontrollo_assente")
        else:
            if pratica["stato"] == "completata":
                self._set_state(pid, "ricomparso", data, "ricontrollo_presente")
                self.db.commit()
                nuova = self.create_case(pratica["broker_id"], pratica["tipo"], pratica["lingua"],
                                         pratica["esposizione_id"], parent_id=pid)
                risultato["nuova_pratica"] = nuova
            else:
                self._event(pid, "ricontrollo_presente", data)
        self.db.commit()
        return {"pratica": self.case(pid), **risultato}

    # --- attività in scadenza ------------------------------------------------

    def due(self, oggi: date | None = None) -> list[dict]:
        oggi = oggi or today()
        self.refresh(oggi)
        catalogo = load_catalog()
        tasks: list[dict] = []

        def add(tipo: str, pid: int | None, testo: str, comando: str | None = None) -> None:
            tasks.append({"tipo": tipo, "pratica": pid, "descrizione": testo, "comando": comando})

        for m in self.messages("bozza"):
            add("conferma", m["pratica_id"], f"Bozza {m['tipo']} da rivedere e confermare (messaggio {m['id']})",
                "send --anteprima")
        for m in self.messages("pronto"):
            azione = "invia il file .eml dal tuo client" if m["tipo"] != "manuale" else "completa la checklist"
            add("invio_manuale", m["pratica_id"], f"Messaggio {m['id']} pronto: {azione}, poi registra l'invio",
                f"send --segna-inviato {m['id']}")
        for p in self.cases():
            nome = catalogo.get(p["broker_id"], {}).get("nome", p["broker_id"])
            if p["stato"] == "scaduta" and not p["sollecito_il"]:
                add("sollecito", p["id"], f"{nome}: termine scaduto il {p['scadenza']}", f"followup {p['id']}")
            elif p["stato"] == "scaduta" and oggi > date.fromisoformat(p["scadenza_sollecito"]):
                add("reclamo", p["id"], f"{nome}: sollecito senza esito", f"escalate {p['id']}")
            elif p["stato"] == "info_richieste":
                add("azione_utente", p["id"], f"{nome}: il titolare chiede informazioni, decidi tu cosa fornire")
            elif p["stato"] == "rifiutata":
                add("valuta_rifiuto", p["id"], f"{nome}: richiesta rifiutata, valuta motivazione o reclamo",
                    f"escalate {p['id']}")
            elif p["stato"] == "completata" and p["ricontrollo_il"] and date.fromisoformat(p["ricontrollo_il"]) <= oggi:
                add("ricontrollo", p["id"], f"{nome}: ricontrollo periodico dovuto",
                    f"recheck {p['id']} --esito presente|assente")
        con_pratica = {p["esposizione_id"] for p in self.cases()} | {
            e["id"] for e in self.exposures()
            if any(p["broker_id"] == e["broker_id"] for p in self.cases())}
        for e in self.exposures():
            if e["presente"] and e["id"] not in con_pratica:
                add("esposizione", None, f"Esposizione {e['id']} su {host_of(e['url'])} senza pratica",
                    f"pratica nuova --broker {e['broker_id']} --esposizione {e['id']}" if e["broker_id"] else "add")
        return tasks

    # --- riepilogo, esportazione, cancellazione -----------------------------

    def status(self) -> dict:
        self.refresh()
        catalogo = load_catalog()
        per_stato: dict[str, int] = {}
        pratiche = []
        for p in self.cases():
            per_stato[p["stato"]] = per_stato.get(p["stato"], 0) + 1
            pratiche.append({
                "id": p["id"], "riferimento": riferimento(p["id"]), "broker": p["broker_id"],
                "nome": catalogo.get(p["broker_id"], {}).get("nome", p["broker_id"]),
                "tipo": p["tipo"], "stato": p["stato"], "inviata_il": p["inviata_il"],
                "scadenza": p["scadenza"], "ricontrollo_il": p["ricontrollo_il"],
            })
        try:
            profilo = self.mask_profile(self.get_profile())
        except NaloError:
            profilo = None
        return {
            "generato_il": today().isoformat(),
            "profilo": profilo,
            "totale_pratiche": len(pratiche),
            "per_stato": per_stato,
            "pratiche": pratiche,
            "esposizioni": [{"id": e["id"], "url": mask_url(e["url"]), "broker": e["broker_id"],
                             "presente": bool(e["presente"])} for e in self.exposures()],
            "attivita": len(self.due()),
        }

    def export_all(self) -> dict:
        """Esporta l'intero archivio IN CHIARO (diritto dell'utente sui propri dati)."""
        tabelle = ("profilo", "esposizioni", "pratiche", "messaggi", "eventi", "prove")
        out = {t: [dict(r) for r in self.db.execute(f"SELECT * FROM {t}")] for t in tabelle}
        out["esportato_il"] = today().isoformat()
        return out


def wipe(conferma: str, home: Path | None = None) -> Path:
    if conferma != FRASE_WIPE:
        raise NaloError(f"Per distruggere l'archivio scrivi esattamente: --conferma \"{FRASE_WIPE}\"")
    home = (home or nalo_home()).resolve()
    if not home.exists():
        return home
    # Difesa contro un NALO_HOME sbagliato: si cancella solo una cartella di Nalo.
    if home in (Path.home().resolve(), Path(home.anchor)) or not (home / "nalo.db").exists():
        raise NaloError(f"{home} non sembra un archivio di Nalo (manca nalo.db): non cancello nulla")
    shutil.rmtree(home)
    return home
