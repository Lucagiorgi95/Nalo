import re
import unittest

import _base  # noqa: F401
from _base import PROFILO
from nalolib import NaloError
from nalolib.templates import LINGUE, TIPI_RICHIESTA, identificativi, render, render_markdown
from nalolib.util import TEMPLATES_DIR

VARS = {
    "riferimento": "NALO-00001", "broker_nome": "Esempio S.r.l.", "identificativi": "- Nome: Mario Rossi",
    "nome": "Mario Rossi", "data": "2026-01-31", "data_richiesta": "2026-01-01",
    "scadenza": "2026-02-02", "giorni_sollecito": "15",
}


class TemplatesTest(unittest.TestCase):
    def test_tutti_i_modelli_si_compilano(self):
        for nome in (*TIPI_RICHIESTA, "sollecito"):
            for lingua in LINGUE:
                oggetto, corpo = render(nome, lingua, VARS)
                self.assertIn("NALO-00001", oggetto)
                self.assertNotRegex(oggetto + corpo, r"\$[a-z_]+", f"{nome}.{lingua}")
                self.assertLess(len(corpo.splitlines()), 40, "modello troppo lungo")

    def test_variabile_mancante_e_errore(self):
        with self.assertRaises(NaloError):
            render("cancellazione", "it", {"nome": "x"})

    def test_reclamo(self):
        testo = render_markdown("reclamo.it.md", {
            **VARS, "broker_dominio": "example.com", "contatto": "privacy@example.com",
            "richiesta_tipo": "cancellazione", "esito": "Nessuna risposta.", "cronologia": "- x",
            "allegati": "- y"})
        self.assertIn("art. 77", testo)
        self.assertNotRegex(testo, r"\$[a-z_]+")

    def test_minimizzazione(self):
        blocco = identificativi(PROFILO, ["nome", "email"], "it", ["https://persone.example.com/p/1"])
        self.assertIn("Mario Rossi", blocco)
        self.assertIn("mario.rossi@example.com", blocco)
        self.assertNotIn("000 0000000", blocco)  # telefono non richiesto
        self.assertNotIn("Esempiopoli", blocco)  # città non richiesta
        self.assertNotIn("persone.example.com/p/1", blocco)  # URL non richiesto

    def test_nessun_dato_sensibile_nei_modelli(self):
        for path in TEMPLATES_DIR.iterdir():
            testo = path.read_text(encoding="utf-8").lower()
            self.assertIsNone(re.search(r"\$(codice_fiscale|documento|data_nascita)", testo), path.name)


if __name__ == "__main__":
    unittest.main()
