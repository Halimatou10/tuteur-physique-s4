"""Tests des routes HTTP de l'application FastAPI."""

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import app as app_module


class TestApplication(unittest.TestCase):
    def test_get_accueil_renvoie_la_page_html(self) -> None:
        with (
            patch.object(app_module, "_index_initialise", False),
            patch("app.charger_env"),
            patch("app.extraire_passages", return_value=[]),
            patch("app.initialiser_index"),
            TestClient(app_module.app) as client,
        ):
            response = client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Tuteur de physique - Senior 4 (manuel REB)", response.text)
        self.assertIn(
            "Réponse générée par une IA. Vérifie toujours les pages citées dans le manuel.",
            response.text,
        )

    def test_post_question_vide_renvoie_400(self) -> None:
        with (
            patch.object(app_module, "_index_initialise", False),
            patch("app.charger_env"),
            patch("app.extraire_passages", return_value=[]),
            patch("app.initialiser_index"),
            TestClient(app_module.app) as client,
        ):
            response = client.post("/question", json={"question": ""})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "La question ne peut pas être vide.")


if __name__ == "__main__":
    unittest.main()
