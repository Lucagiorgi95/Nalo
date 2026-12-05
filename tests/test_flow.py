import json
import os
import stat
import unittest
from datetime import date

from _base import FIXTURES, NaloTestCase
from nalolib import NaloError
from nalolib.states import STATI, TRANSIZIONI, check_transition
from nalolib.store import wipe


class StatiTest(unittest.TestCase):
    def test_tutti_gli_stati_hanno_transizioni(self):
        self.assertEqual(set(TRANSIZIONI), set(STATI))
        for dest in TRANSIZIONI.values():
            self.assertLessEqual(dest, set(STATI))

    def test_transizioni_vietate(self):
        for da, a in [("da_inviare", "completata"), ("completata", "inviata"),
                      ("ricomparso", "da_inviare"), ("inviata", "reclamo_pronto")]:
            with self.assertRaises(NaloError):
                check_transition(da, a)


class FlussoTest(NaloTestCase):
    oggi = "2026-01-31"

    def _invia(self, st, broker="esempio-persone", data="2026-01-31"):
        p = st.create_case(broker)
        r = st.preview()
        pronti = st.confirm(r["token"])
        for m in pronti:
            st.mark_sent(m["id"])
        return st.case(p["id"]), pronti

    def test_ciclo_completo_fino_al_reclamo(self):
        st = self.store()
        e = st.add_exposure("https://persone.example.com/p/mario-rossi?utm_source=x")
        self.assertEqual(e["broker_id"], "esempio-persone")
        p = st.create_case("esempio-persone", esposizione_id=e["id"])
        self.assertEqual(p["stato"], "da_inviare")

        anteprima = st.preview()
        msg = anteprima["messaggi"][0]
        self.assertEqual(msg["destinatario"], "privacy@persone.example.com")
        self.assertIn("persone.example.com/p/mario-rossi", msg["corpo"])  # url_esposizione richiesto
        self.assertNotIn("utm_source", msg["corpo"])

        pronti = st.confirm(anteprima["token"])
        eml = pronti[0]["file"]
        self.assertTrue(os.path.exists(eml))
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(os.stat(eml).st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(os.stat(self.home).st_mode), 0o700)
        with open(eml, "rb") as fh:
            contenuto = fh.read().decode("utf-8", "replace")
        self.assertIn("To: privacy@persone.example.com", contenuto)
        self.assertEqual(st.case(p["id"])["stato"], "da_inviare")  # niente è partito

        st.mark_sent(pronti[0]["id"])
        p = st.case(p["id"])
        self.assertEqual((p["stato"], p["scadenza"]), ("inviata", "2026-03-02"))

        self.set_oggi("2026-03-02")
        self.assertEqual(st.refresh(), [])  # il giorno della scadenza è ancora in termine
        self.set_oggi("2026-03-03")
        self.assertEqual(st.refresh(), [p["id"]])
        self.assertIn("sollecito", [t["tipo"] for t in st.due()])

        with self.assertRaises(NaloError):
            st.escalate(p["id"])  # serve prima il sollecito
        sollecito = st.followup(p["id"])
        self.assertIn("2026-01-31", sollecito["corpo"])
        r = st.preview()
        st.mark_sent(st.confirm(r["token"])[0]["id"])
        self.assertEqual(st.case(p["id"])["scadenza_sollecito"], "2026-03-18")

        with self.assertRaises(NaloError):
            st.escalate(p["id"])  # il sollecito non è ancora scaduto
        self.set_oggi("2026-03-19")
        self.assertIn("reclamo", [t["tipo"] for t in st.due()])
        out = st.escalate(p["id"])
        self.assertEqual(out["pratica"]["stato"], "reclamo_pronto")
        with open(out["reclamo"], encoding="utf-8") as fh:
            reclamo = fh.read()
        self.assertIn("Esempio Persone S.r.l.", reclamo)
        self.assertIn("2026-03-03: termine_scaduto", reclamo)
        self.assertEqual(len([f for f in os.listdir(out["cartella"]) if f.endswith(".eml")]), 2)

    def test_conferma_senza_prova_impossibile(self):
        st = self.store()
        p, _ = self._invia(st)
        with self.assertRaises(NaloError):
            st.record_reply(p["id"], "confermata")  # manca il file
        with self.assertRaises(NaloError):
            st._set_state(p["id"], "completata", date(2026, 2, 1), "x")

    def test_conferma_ricontrollo_e_ricomparsa(self):
        st = self.store()
        e = st.add_exposure("https://persone.example.com/p/mario-rossi")
        p = st.create_case("esempio-persone", esposizione_id=e["id"])
        st.mark_sent(st.confirm(st.preview()["token"])[0]["id"])
        self.set_oggi("2026-02-10")
        p = st.record_reply(p["id"], "confermata", FIXTURES / "risposta_conferma.eml")
        self.assertEqual(p["stato"], "completata")
        self.assertEqual(p["ricontrollo_il"], "2026-04-11")  # ricerca persone: 60 giorni

        self.assertNotIn("ricontrollo", [t["tipo"] for t in st.due()])
        self.set_oggi("2026-04-11")
        self.assertIn("ricontrollo", [t["tipo"] for t in st.due()])

        r = st.recheck(p["id"], "assente")
        self.assertEqual(r["pratica"]["stato"], "completata")
        self.assertEqual(r["pratica"]["ricontrollo_il"], "2026-06-10")

        self.set_oggi("2026-06-10")
        r = st.recheck(p["id"], "presente", "https://persone.example.com/p/mario-rossi")
        self.assertEqual(r["pratica"]["stato"], "ricomparso")
        nuova = r["nuova_pratica"]
        self.assertEqual((nuova["stato"], nuova["parent_id"]), ("da_inviare", p["id"]))

    def test_ricontrollo_assente_completa_pratica_in_attesa(self):
        st = self.store()
        p, _ = self._invia(st)
        r = st.recheck(p["id"], "assente")
        self.assertEqual(r["pratica"]["stato"], "completata")

    def test_deduplica(self):
        st = self.store()
        st.create_case("esempio-persone")
        with self.assertRaises(NaloError):
            st.create_case("esempio-persone")
        st.create_case("esempio-persone", tipo="accesso")  # tipo diverso: ammesso
        a = st.add_exposure("https://Persone.example.com/p/1/?utm_campaign=z#top")
        b = st.add_exposure("https://persone.example.com/p/1")
        self.assertEqual(a["id"], b["id"])
        self.assertTrue(b["duplicata"])

    def test_broker_non_verificato_bloccato(self):
        st = self.store()
        with self.assertRaises(NaloError):
            st.create_case("esempio-non-verificato")
        self.assertEqual(st.cases(), [])

    def test_token(self):
        st = self.store()
        st.create_case("esempio-persone")
        with self.assertRaises(NaloError):
            st.confirm("FALSO")
        r = st.preview()
        st.db.execute("UPDATE messaggi SET corpo = corpo || 'modificato'")
        st.db.commit()
        with self.assertRaises(NaloError):
            st.confirm(r["token"])  # testo cambiato dopo l'anteprima
        r = st.preview()
        st.confirm(r["token"])
        with self.assertRaises(NaloError):
            st.confirm(r["token"])  # monouso

    def test_segna_inviato_richiede_conferma(self):
        st = self.store()
        st.create_case("esempio-persone")
        with self.assertRaises(NaloError):
            st.mark_sent(1)

    def test_info_richieste_fa_ripartire_il_termine(self):
        st = self.store()
        p, _ = self._invia(st)
        self.set_oggi("2026-02-05")
        p = st.record_reply(p["id"], "info_richieste", FIXTURES / "risposta_sospetta.eml")
        self.assertEqual(p["stato"], "info_richieste")
        self.set_oggi("2026-04-01")
        self.assertEqual(st.refresh(), [])  # in attesa dell'utente: niente scadenza
        tmp = self.home / "corpo.txt"
        tmp.write_text("Ecco le informazioni minime richieste.", encoding="utf-8")
        m = st.add_custom_message(p["id"], "Re: rif. NALO-00001", tmp.read_text(encoding="utf-8"))
        st.mark_sent(st.confirm(st.preview([m["id"]])["token"])[0]["id"])
        p = st.case(p["id"])
        self.assertEqual((p["stato"], p["scadenza"]), ("in_attesa", "2026-05-04"))  # 1/5 festivo, 2-3 weekend

    def test_proroga(self):
        st = self.store()
        p, _ = self._invia(st)
        self.set_oggi("2026-02-20")
        p = st.record_reply(p["id"], "proroga")
        self.assertEqual((p["stato"], p["proroga"], p["scadenza"]), ("in_attesa", 1, "2026-04-30"))

    def test_proroga_tardiva_non_estende(self):
        st = self.store()
        p, _ = self._invia(st)
        self.set_oggi("2026-03-03")
        st.refresh()
        p = st.record_reply(p["id"], "proroga")
        self.assertEqual((p["proroga"], p["scadenza"]), (0, "2026-03-02"))

    def test_canale_form_produce_checklist(self):
        st = self.store()
        st.create_case("esempio-modulo")
        pronto = st.confirm(st.preview()["token"])[0]
        self.assertTrue(pronto["file"].endswith("-manuale.md"))
        with open(pronto["file"], encoding="utf-8") as fh:
            testo = fh.read()
        self.assertIn("CAPTCHA", testo)
        self.assertIn("+39 000 0000000", testo)  # telefono richiesto dal broker
        self.assertNotIn("mario.rossi@example.com", testo)  # email non richiesta

    def test_profilo_minimo(self):
        st = self.store(with_profile=False)
        with self.assertRaises(NaloError):
            st.set_profile({"nome": "Mario Rossi", "email": ["m@example.com"], "codice_fiscale": "X"})
        with self.assertRaises(NaloError):
            st.create_case("esempio-persone")  # profilo assente

    def test_status_mascherato(self):
        st = self.store()
        st.add_exposure("https://persone.example.com/p/mario-rossi")
        st.create_case("esempio-persone")
        dump = json.dumps(st.status(), ensure_ascii=False)
        for segreto in ("Mario", "Rossi", "mario.rossi", "0000000", "Esempiopoli", "mario-rossi"):
            self.assertNotIn(segreto, dump)

    def test_wipe(self):
        st = self.store()
        st.close()
        self._stores.clear()
        with self.assertRaises(NaloError):
            wipe("si")
        wipe("CANCELLA TUTTO")
        self.assertFalse(self.home.exists())

    def test_wipe_rifiuta_cartelle_estranee(self):
        estranea = self.home.parent / "altro"
        estranea.mkdir()
        (estranea / "file.txt").write_text("x")
        with self.assertRaises(NaloError):
            wipe("CANCELLA TUTTO", estranea)
        self.assertTrue(estranea.exists())



class AltriDominiTest(NaloTestCase):
    def test_esposizione_su_altro_dominio_ufficiale(self):
        st = self.store()
        e = st.add_exposure("https://www.persone-privacy.example.org/scheda/1")
        self.assertEqual(e["broker_id"], "esempio-persone")

    def test_avviso_limitazioni(self):
        st = self.store()
        p = st.create_case("esempio-marketing")
        self.assertIn("limiti alla cancellazione", p["avviso"])
        p2 = st.create_case("esempio-marketing", tipo="accesso")
        self.assertNotIn("avviso", p2)


if __name__ == "__main__":
    unittest.main()
