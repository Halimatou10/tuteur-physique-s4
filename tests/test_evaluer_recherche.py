"""Tests des calculs de l'évaluation de recherche."""

import unittest
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from evaluer_recherche import calculer_resultat, evaluer


class TestCalculEvaluation(unittest.TestCase):
    def test_question_de_pages_et_question_de_refus(self) -> None:
        resultats_pages = [
            SimpleNamespace(passage=SimpleNamespace(page=220), score=0.04),
            SimpleNamespace(passage=SimpleNamespace(page=225), score=0.03),
        ]
        question_pages = {"question": "question fictive", "page_min": 221, "page_max": 230}
        question_refus = {"question": "autre question fictive", "attendu": "refus"}

        evaluation_pages = calculer_resultat(question_pages, resultats_pages)
        evaluation_refus = calculer_resultat(question_refus, [])

        self.assertTrue(evaluation_pages.reussite_top4)
        self.assertFalse(evaluation_pages.reussite_rang1)
        self.assertEqual(evaluation_pages.pages, [220, 225])
        self.assertEqual(evaluation_pages.score_meilleur, 0.04)
        self.assertTrue(evaluation_refus.refus_correct)
        self.assertIsNone(evaluation_refus.reussite_top4)
        self.assertIsNone(evaluation_refus.reussite_rang1)

    def test_totaux_et_prefixes_distinguent_rang1_et_refus(self) -> None:
        questions = [
            {"question": "page correcte", "page_min": 221, "page_max": 230},
            {"question": "refus correct", "attendu": "refus"},
        ]
        resultat = SimpleNamespace(passage=SimpleNamespace(page=225), score=0.04)
        sortie = StringIO()
        with (
            patch("evaluer_recherche.rechercher", side_effect=[[resultat], []]),
            redirect_stdout(sortie),
        ):
            evaluer(questions)

        lignes = sortie.getvalue().splitlines()
        self.assertIn("rang 1 : OK | page correcte", lignes[0])
        self.assertIn("refus : OK | refus correct", lignes[1])
        ligne_total = next(ligne for ligne in lignes if ligne.startswith("Réussite rang 1 :"))
        ligne_refus = next(ligne for ligne in lignes if ligne.startswith("Refus corrects :"))
        self.assertEqual(ligne_total, "Réussite rang 1 : 1/1")
        self.assertEqual(ligne_refus, "Refus corrects : 1/1")


if __name__ == "__main__":
    unittest.main()
