"""Tests unitaires de la configuration locale du point d'entrée."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from main import charger_env, chemin_du_manuel


class TestConfiguration(unittest.TestCase):
    def test_charger_env_lit_sans_ecraser_une_variable_existante(self) -> None:
        with tempfile.TemporaryDirectory() as dossier:
            env = Path(dossier) / ".env"
            env.write_text("MANUAL_PATH=manuel.pdf\nAPI_KEY=example\n", encoding="utf-8")
            with patch.dict(os.environ, {"MANUAL_PATH": "deja-configure.pdf"}, clear=False):
                charger_env(env)
                self.assertEqual(os.environ["MANUAL_PATH"], "deja-configure.pdf")
                self.assertEqual(os.environ["API_KEY"], "example")

    def test_chemin_du_manuel_resout_un_chemin_relatif(self) -> None:
        with patch.dict(os.environ, {"MANUAL_PATH": "data/manuel.pdf"}, clear=False):
            self.assertEqual(chemin_du_manuel(), Path(__file__).resolve().parents[1] / "data/manuel.pdf")


if __name__ == "__main__":
    unittest.main()
