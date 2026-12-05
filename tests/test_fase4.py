"""Modifica bozze, catalogo personale, SMTP/IMAP (con server finti), credenziali."""
import contextlib
import io
import json
import os
import unittest
from datetime import date
from unittest import mock

from _base import FIXTURES, NaloTestCase
from nalolib import NaloError, catalog, credenziali, mailio
from nalolib.cli import main


class BozzeTest(NaloTestCase):
    def test_modifica_bozza_invalida_token(self):
        st = self.store()
        st.create_case("esempio-persone")
        r = st.preview()
        mid = r["messaggi"][0]["id"]
        st.edit_message(mid, "Testo corretto: sono vostro cliente dal 2020.")
        with self.assertRaises(NaloError):
            st.confirm(r["token"])  # il testo è cambiato dopo l'anteprima
        r2 = st.preview()
        self.assertIn("vostro cliente", r2["messaggi"][0]["corpo"])
        st.confirm(r2["token"])
        with self.assertRaises(NaloError):
            st.edit_message(mid, "troppo tardi")  # non è più una bozza


class CatalogoPersonaleTest(NaloTestCase):
    def voce(self, **kw):
        base = {"id": "mio-sito", "nome": "Sito Esempio", "dominio": "sito.example.com", "paese": "IT",
                "categoria": "altro", "tipo_ricontrollo": "broker", "canale": "email",
                "contatto": "privacy@sito.example.com", "dati_richiesti": ["nome", "email"],
                "fonte_ufficiale": "https://sito.example.com/privacy", "ultima_verifica": "2026-01-31",
                "verificato": False}
        base.update(kw)
        return base

    def test_aggiunta_e_blocco_finche_non_verificata(self):
        catalog.save_personal_entry(self.voce())
        st = self.store()
        with self.assertRaises(NaloError):
            st.create_case("mio-sito")
        catalog.save_personal_entry(self.voce(verificato=True))
        self.assertEqual(st.create_case("mio-sito")["stato"], "da_inviare")
        self.assertEqual(catalog.get_broker("mio-sito")["origine"], "personale")

    def test_contatto_fuori_dominio_rifiutato(self):
        with self.assertRaises(NaloError):
            catalog.save_personal_entry(self.voce(contatto="privacy@altro.example.net"))

    def test_id_ufficiale_rifiutato(self):
        with self.assertRaises(NaloError):
            catalog.save_personal_entry(self.voce(id="esempio-persone"))

    def test_rimozione(self):
        catalog.save_personal_entry(self.voce())
        catalog.remove_personal_entry("mio-sito")
        with self.assertRaises(NaloError):
            catalog.get_broker("mio-sito")


class FakeSMTP:
    inviati: list = []

    def __init__(self, *a, **kw):
        pass

    def login(self, user, password):
        self.user = user

    def starttls(self, context=None):
        pass

    def send_message(self, msg):
        FakeSMTP.inviati.append(msg)

    def quit(self):
        pass


class SmtpTest(NaloTestCase):
    def setUp(self):
        super().setUp()
        FakeSMTP.inviati = []
        patches = [mock.patch.dict(os.environ, {"NALO_SMTP_HOST": "smtp.example.com",
                                                "NALO_SMTP_PASSWORD": "finta"}),
                   mock.patch("smtplib.SMTP_SSL", FakeSMTP)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def _pronto(self, st):
        st.create_case("esempio-persone")
        return st.confirm(st.preview()["token"])[0]

    def test_invio_aggiorna_la_pratica(self):
        st = self.store()
        m = self._pronto(st)
        pratiche = st.send_smtp([m["id"]])
        self.assertEqual(pratiche[0]["stato"], "inviata")
        self.assertEqual(FakeSMTP.inviati[0]["To"], "privacy@persone.example.com")

    def test_bozza_non_inviabile(self):
        st = self.store()
        st.create_case("esempio-persone")
        with self.assertRaises(NaloError):
            st.send_smtp([1])
        self.assertEqual(FakeSMTP.inviati, [])

    def test_senza_terminale_interattivo_non_parte_nulla(self):
        st = self.store()
        m = self._pronto(st)
        st.close()
        self._stores.clear()
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch("sys.stdin.isatty", return_value=False):
            code = main(["--json", "send", "--smtp", str(m["id"])])
        self.assertEqual(code, 2)
        self.assertIn("terminale interattivo", json.loads(out.getvalue())["errore"])
        self.assertEqual(FakeSMTP.inviati, [])

    def test_conferma_digitata_sbagliata(self):
        st = self.store()
        m = self._pronto(st)
        st.close()
        self._stores.clear()
        with mock.patch("sys.stdin.isatty", return_value=True), \
                mock.patch("sys.stdout.isatty", return_value=True), \
                mock.patch("builtins.input", return_value="si"), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = main(["send", "--smtp", str(m["id"])])
        self.assertEqual(code, 2)
        self.assertEqual(FakeSMTP.inviati, [])


class FakeIMAP:
    messaggi: list[bytes] = []

    def __init__(self, *a, **kw):
        pass

    def login(self, u, p):
        pass

    def select(self, box, readonly=False):
        assert readonly, "la casella va aperta in sola lettura"
        return "OK", [b"1"]

    def search(self, charset, *criteri):
        return "OK", [b" ".join(str(i + 1).encode() for i in range(len(self.messaggi)))]

    def fetch(self, num, what):
        assert "PEEK" in what, "non bisogna segnare le email come lette"
        return "OK", [(b"1 (BODY[] {1})", self.messaggi[int(num) - 1])]

    def logout(self):
        pass


class ImapTest(NaloTestCase):
    oggi = "2026-02-10"

    def test_scarica_solo_email_dei_broker(self):
        FakeIMAP.messaggi = [
            (FIXTURES / "risposta_conferma.eml").read_bytes(),
            b"From: amico@example.net\r\nSubject: cena\r\n\r\nciao\r\n",
        ]
        st = self.store()
        st.create_case("esempio-persone")
        st.mark_sent(st.confirm(st.preview()["token"])[0]["id"])
        with mock.patch.dict(os.environ, {"NALO_IMAP_HOST": "imap.example.com", "NALO_IMAP_PASSWORD": "x"}), \
                mock.patch("imaplib.IMAP4_SSL", FakeIMAP):
            trovate = st.fetch_inbox(date(2026, 1, 1))
        self.assertEqual(len(trovate), 1)
        self.assertEqual(trovate[0]["pratiche_candidate"], [1])
        self.assertTrue(trovate[0]["riferimento_in_oggetto"])
        self.assertEqual(len(list((self.home / "inbox").iterdir())), 1)  # l'email personale non è salvata

    def test_data_imap_indipendente_dal_locale(self):
        self.assertEqual(mailio._imap_date(date(2026, 3, 5)), "05-Mar-2026")


class CredenzialiTest(unittest.TestCase):
    def test_variabile_ambiente(self):
        with mock.patch.dict(os.environ, {"NALO_SMTP_PASSWORD": "segreta"}):
            self.assertEqual(credenziali.get_secret("smtp"), "segreta")

    def test_assente(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("NALO_")}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(credenziali, "_windows_cred_read", return_value=None), \
                mock.patch.object(credenziali, "_run", return_value=None):
            with self.assertRaises(NaloError):
                credenziali.get_secret("nalo-test-inesistente")


if __name__ == "__main__":
    unittest.main()
