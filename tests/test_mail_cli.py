import contextlib
import io
import json

from _base import FIXTURES, NaloTestCase
from nalolib.cli import main
from nalolib.mail import analyze_eml


class AnalisiEmailTest(NaloTestCase):
    def test_email_sospetta(self):
        r = analyze_eml(FIXTURES / "risposta_sospetta.eml", ["persone.example.com"])
        anomalie = " ".join(r["anomalie"])
        self.assertIn("altro-dominio.example.org", anomalie)  # link e Reply-To estranei
        self.assertIn("Reply-To", anomalie)
        self.assertIn("documenti", anomalie)
        self.assertIn("agente", anomalie)
        domini = {l["dominio"]: l["dominio_atteso"] for l in r["link"]}
        self.assertTrue(domini["persone.example.com"])
        self.assertFalse(domini["upload.altro-dominio.example.org"])
        self.assertFalse(domini["evil.example.net"])

    def test_email_pulita(self):
        r = analyze_eml(FIXTURES / "risposta_conferma.eml", ["persone.example.com"])
        self.assertEqual(r["anomalie"], [])

    def test_sottodominio_ingannevole(self):
        from nalolib.util import domain_matches
        self.assertTrue(domain_matches("www.persone.example.com", "persone.example.com"))
        self.assertFalse(domain_matches("persone.example.com.evil.example.net", "persone.example.com"))
        self.assertFalse(domain_matches("fakepersone.example.com", "persone.example.com"))


class CliTest(NaloTestCase):
    def run_cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["--json", *argv] if "--json" not in argv else list(argv))
        return code, json.loads(out.getvalue()) if out.getvalue().strip() else None

    def test_ciclo_cli(self):
        code, _ = self.run_cli("setup", "--nome", "Mario Rossi", "--email", "mario.rossi@example.com")
        self.assertEqual(code, 0)
        code, p = self.run_cli("pratica", "nuova", "--broker", "esempio-marketing")
        self.assertEqual((code, p["stato"], p["lingua"]), (0, "da_inviare", "en"))
        code, r = self.run_cli("send", "--conferma", "NONVALIDO")
        self.assertEqual(code, 2)
        self.assertIn("errore", r)
        code, r = self.run_cli("send", "--anteprima")
        self.assertEqual(r["messaggi"][0]["destinatario"], "dpo@marketing.example.com")
        code, pronti = self.run_cli("send", "--conferma", r["token"])
        self.assertEqual(code, 0)
        code, p = self.run_cli("send", "--segna-inviato", str(pronti[0]["id"]))
        self.assertEqual(p["stato"], "inviata")
        code, s = self.run_cli("status")
        self.assertEqual(s["per_stato"], {"inviata": 1})
        code, tasks = self.run_cli("due")
        self.assertEqual(tasks, [])

    def test_broker_non_verificato_cli(self):
        self.run_cli("setup", "--nome", "Mario Rossi", "--email", "mario.rossi@example.com")
        code, r = self.run_cli("pratica", "nuova", "--broker", "esempio-non-verificato")
        self.assertEqual(code, 2)
        self.assertIn("non è verificato", r["errore"])


class AnalisiAltriDominiTest(NaloTestCase):
    def test_altri_domini_accettati(self):
        r = analyze_eml(FIXTURES / "risposta_sospetta.eml",
                        ["persone.example.com", "persone-privacy.example.org"])
        domini = {l["dominio"]: l["dominio_atteso"] for l in r["link"]}
        self.assertTrue(domini["persone.example.com"])
        self.assertFalse(domini["upload.altro-dominio.example.org"])
