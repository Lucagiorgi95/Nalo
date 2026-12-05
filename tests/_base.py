"""Base comune: archivio temporaneo, catalogo fittizio, data fissata."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins" / "nalo" / "skills" / "nalo" / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(SCRIPTS))

from nalolib import catalog  # noqa: E402
from nalolib.store import Store  # noqa: E402

PROFILO = {
    "nome": "Mario Rossi",
    "varianti": ["M. Rossi"],
    "email": ["mario.rossi@example.com"],
    "telefono": ["+39 000 0000000"],
    "citta": ["Esempiopoli"],
    "paese": "IT",
    "lingua": "it",
}


class NaloTestCase(unittest.TestCase):
    oggi = "2026-01-31"

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name) / "nalo-home"
        patches = [
            mock.patch.dict(os.environ, {"NALO_HOME": str(self.home), "NALO_OGGI": self.oggi}),
            mock.patch.object(catalog, "CATALOG_PATH", FIXTURES / "catalogo_test.json"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self._stores: list[Store] = []
        self.addCleanup(self._cleanup)

    def _cleanup(self) -> None:
        for st in self._stores:
            st.close()
        self._tmp.cleanup()

    def store(self, with_profile: bool = True) -> Store:
        st = Store()
        self._stores.append(st)
        if with_profile:
            st.set_profile(dict(PROFILO))
        return st

    def set_oggi(self, value: str) -> None:
        os.environ["NALO_OGGI"] = value
