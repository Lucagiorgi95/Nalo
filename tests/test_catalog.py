import copy
import json
import unittest
from datetime import date

from _base import FIXTURES, NaloTestCase
from nalolib import NaloError, catalog

OGGI = date(2026, 6, 1)


def fixture():
    return json.loads((FIXTURES / "catalogo_test.json").read_text(encoding="utf-8"))


class SchemaTest(unittest.TestCase):
    def test_fixture_valida(self):
        self.assertEqual(catalog.validate_catalog(fixture(), OGGI), [])

    def test_catalogo_reale_valido(self):
        data = json.loads(catalog.CATALOG_PATH.read_text(encoding="utf-8"))
        self.assertEqual(catalog.validate_catalog(data), [])

    def _errori(self, mutate):
        data = fixture()
        mutate(data["broker"][0])
        return catalog.validate_catalog(data, OGGI)

    def test_campo_mancante(self):
        self.assertTrue(any("fonte_ufficiale" in e for e in self._errori(lambda b: b.pop("fonte_ufficiale"))))

    def test_campo_extra(self):
        self.assertTrue(self._errori(lambda b: b.update(extra=1)))

    def test_enum_e_pattern(self):
        self.assertTrue(self._errori(lambda b: b.update(canale="fax")))
        self.assertTrue(self._errori(lambda b: b.update(paese="ita")))
        self.assertTrue(self._errori(lambda b: b.update(fonte_ufficiale="http://x.example.com")))
        self.assertTrue(self._errori(lambda b: b.update(verificato="si")))

    def test_contatto_coerente_con_canale(self):
        self.assertTrue(self._errori(lambda b: b.update(contatto="https://persone.example.com/form")))
        self.assertTrue(self._errori(lambda b: b.update(canale="form", contatto="privacy@x.example.com")))

    def test_data_futura_e_non_valida(self):
        self.assertTrue(self._errori(lambda b: b.update(ultima_verifica="2027-01-01")))
        self.assertTrue(self._errori(lambda b: b.update(ultima_verifica="2026-02-30")))

    def test_id_duplicato(self):
        data = fixture()
        data["broker"].append(copy.deepcopy(data["broker"][0]))
        self.assertTrue(any("duplicato" in e for e in catalog.validate_catalog(data, OGGI)))

    def test_nome_obbligatorio_nei_dati_richiesti(self):
        self.assertTrue(self._errori(lambda b: b.update(dati_richiesti=["email"])))

    def test_dati_non_ammessi(self):
        self.assertTrue(self._errori(lambda b: b.update(dati_richiesti=["nome", "codice_fiscale"])))


class UsableTest(NaloTestCase):
    def test_non_verificato_bloccato(self):
        with self.assertRaises(NaloError):
            catalog.require_usable(catalog.get_broker("esempio-non-verificato"))
        catalog.require_usable(catalog.get_broker("esempio-persone"))

    def test_catalogo_personale_non_ridefinisce_ufficiale(self):
        self.home.mkdir(parents=True)
        data = {"versione": 1, "broker": [fixture()["broker"][0]]}
        (self.home / "catalogo_personale.json").write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(NaloError):
            catalog.load_catalog()


if __name__ == "__main__":
    unittest.main()
