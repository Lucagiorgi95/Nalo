import unittest
from datetime import date

import _base  # noqa: F401  (configura sys.path)
from nalolib import dates


class AddMonthsTest(unittest.TestCase):
    def test_fine_mese_non_esistente(self):
        self.assertEqual(dates.add_months(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(dates.add_months(date(2024, 1, 31), 1), date(2024, 2, 29))  # bisestile
        self.assertEqual(dates.add_months(date(2026, 3, 31), 1), date(2026, 4, 30))
        self.assertEqual(dates.add_months(date(2026, 1, 30), 1), date(2026, 2, 28))

    def test_stesso_giorno(self):
        self.assertEqual(dates.add_months(date(2026, 1, 15), 1), date(2026, 2, 15))
        self.assertEqual(dates.add_months(date(2026, 2, 28), 1), date(2026, 3, 28))

    def test_cambio_anno(self):
        self.assertEqual(dates.add_months(date(2026, 12, 15), 1), date(2027, 1, 15))
        self.assertEqual(dates.add_months(date(2026, 11, 30), 3), date(2027, 2, 28))


class ScadenzaTest(unittest.TestCase):
    def test_31_gennaio_cade_di_sabato(self):
        # 28/2/2026 è sabato: si passa a lunedì 2 marzo.
        self.assertEqual(dates.scadenza_risposta(date(2026, 1, 31)), date(2026, 3, 2))

    def test_giorno_feriale(self):
        self.assertEqual(dates.scadenza_risposta(date(2026, 1, 15)), date(2026, 2, 16))  # 15/2 è domenica
        self.assertEqual(dates.scadenza_risposta(date(2026, 1, 13)), date(2026, 2, 13))  # venerdì

    def test_proroga_tre_mesi_dal_ricevimento(self):
        # 31/1 + 3 mesi = 30/4/2026 (giovedì), non 28/4.
        self.assertEqual(dates.scadenza_risposta(date(2026, 1, 31), proroga=True), date(2026, 4, 30))

    def test_festivi_italiani(self):
        self.assertEqual(dates.pasqua(2026), date(2026, 4, 5))
        self.assertEqual(dates.pasqua(2025), date(2025, 4, 20))
        self.assertEqual(dates.pasqua(2024), date(2024, 3, 31))
        # 6/4/2026 è il lunedì dell'Angelo.
        self.assertEqual(dates.scadenza_risposta(date(2026, 3, 6)), date(2026, 4, 7))
        # 25/4/2026 sabato, 26 domenica → 27.
        self.assertEqual(dates.scadenza_risposta(date(2026, 3, 25)), date(2026, 4, 27))
        # 8/12/2026 è martedì festivo → 9.
        self.assertEqual(dates.scadenza_risposta(date(2026, 11, 8)), date(2026, 12, 9))
        # 1/1/2027 venerdì festivo → lunedì 4.
        self.assertEqual(dates.scadenza_risposta(date(2026, 12, 1)), date(2027, 1, 4))

    def test_proroga_ammessa_solo_nel_primo_mese(self):
        ricezione = date(2026, 1, 31)
        self.assertTrue(dates.proroga_ammessa(ricezione, date(2026, 3, 2)))
        self.assertFalse(dates.proroga_ammessa(ricezione, date(2026, 3, 3)))

    def test_ricontrollo(self):
        self.assertEqual(dates.data_ricontrollo(date(2026, 1, 1), "ricerca_persone"), date(2026, 3, 2))
        self.assertEqual(dates.data_ricontrollo(date(2026, 1, 1), "broker"), date(2026, 4, 1))

    def test_sollecito(self):
        # 2/3/2026 + 15 = 17/3 (martedì)
        self.assertEqual(dates.scadenza_sollecito(date(2026, 3, 2)), date(2026, 3, 17))


if __name__ == "__main__":
    unittest.main()
