"""Tests d'intégration de la recherche sémantique sur le manuel REB."""

import os
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from main import charger_env, chemin_du_manuel
from tuteur.manuel import Passage, extraire_passages
from tuteur.moteur import (
    Resultat,
    SYSTEME_REPONSE,
    _doit_refuser,
    _fusionner_classements,
    _pages_citees,
    ajuster_score,
    initialiser_index,
    repondre,
    reecrire_question,
    rechercher,
)


class TestMoteur(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        # L'index de test utilise le même cache persistant que l'application.
        charger_env()
        passages = extraire_passages(chemin_du_manuel())
        initialiser_index(passages)

    def test_exercice_recoit_une_penalite_de_quinze_pourcent(self) -> None:
        self.assertAlmostEqual(ajuster_score(0.8, "exercice"), 0.68)
        self.assertEqual(ajuster_score(0.8, "cours"), 0.8)

    def test_refus_strictement_selon_score_embeddings(self) -> None:
        self.assertTrue(_doit_refuser(0.4, 0.6))
        self.assertFalse(_doit_refuser(0.7, 0.6))

    def test_rrf_favorise_un_passage_present_dans_les_deux_classements(self) -> None:
        commun = Passage("Kirchhoff current", "Unité 5", "Circuits", 221)
        seulement_vecteur = Passage("Current flow", "Unité 5", "Circuits", 222)
        seulement_bm25 = Passage("Kirchhoff law", "Unité 5", "Circuits", 223)
        passages = {"commun": commun, "vecteur": seulement_vecteur, "bm25": seulement_bm25}

        resultats = _fusionner_classements(
            [("commun", 0.8), ("vecteur", 0.7)],
            [("commun", 2.0), ("bm25", 1.0)],
            passages,
        )

        self.assertEqual(resultats[0].passage, commun)
        self.assertAlmostEqual(resultats[0].score, 2 / 61)

    def test_questions_hors_manuel_sont_refusees(self) -> None:
        questions = [
            "Explain quantum entanglement.",
            "What is the capital of Rwanda?",
            "Who won the 2018 World Cup?",
            "Who is the president of France?",
        ]
        with patch.dict(os.environ, {"SEUIL_SIMILARITE": "0.60"}):
            for question in questions:
                with self.subTest(question=question):
                    self.assertEqual(rechercher(question), [])

    def test_loi_des_noeuds_retourne_la_page_attendue(self) -> None:
        resultats = rechercher("What is Kirchhoff's current law?", k=4)
        self.assertTrue(resultats)
        self.assertTrue(221 <= resultats[0].passage.page <= 232)

    def test_formule_des_lentilles_retourne_la_page_attendue(self) -> None:
        resultats = rechercher("What is the thin lens formula?", k=4)
        self.assertTrue(resultats)
        self.assertTrue(25 <= resultats[0].passage.page <= 28)

    def test_retourne_jusqua_k_resultats_tries_par_score(self) -> None:
        resultats = rechercher("What is Kirchhoff's current law?", k=4)
        self.assertLessEqual(len(resultats), 4)
        self.assertTrue(all(isinstance(resultat, Resultat) for resultat in resultats))
        scores = [resultat.score for resultat in resultats]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_seuil_de_similarite_est_configurable(self) -> None:
        with patch.dict(os.environ, {"SEUIL_SIMILARITE": "0.70"}):
            self.assertEqual(rechercher("What is Kirchhoff's current law?"), [])
        with patch.dict(os.environ, {"SEUIL_SIMILARITE": "0.60"}):
            self.assertTrue(rechercher("What is Kirchhoff's current law?"))

    def test_reecriture_llm_est_utilisee_pour_la_recherche(self) -> None:
        with patch(
            "tuteur.moteur._appeler_llm", return_value="Kirchhoff's first rule, junction rule"
        ) as appeler_llm:
            requete = reecrire_question("State Kirchhoff's current law.")

        self.assertEqual(requete, "Kirchhoff's first rule, junction rule")
        args, _ = appeler_llm.call_args
        self.assertIn("Return only the search query", args[0])
        self.assertEqual(args[1], "State Kirchhoff's current law.")

    def test_reponse_utilise_la_question_originale_et_le_systeme_ancre(self) -> None:
        original = "State Kirchhoff's current law."
        passage = Passage("Current entering a junction equals current leaving it.", "Unit 5", "Kirchhoff's rules", 229)
        resultat = Resultat(passage, 0.03, 0.82)
        with (
            patch.dict(os.environ, {"TUTEUR_DEBUG": "0"}),
            patch("tuteur.moteur.reecrire_question", return_value="junction rule") as reecrire,
            patch("tuteur.moteur.rechercher", return_value=[resultat]) as recherche,
            patch("tuteur.moteur._appeler_llm", return_value="La somme des courants entrants égale celle des courants sortants.") as generer,
        ):
            reponse = repondre(original)

        self.assertIn("courants entrants", reponse)
        reecrire.assert_called_once_with(original)
        recherche.assert_called_once_with("junction rule", k=4, details=None)
        systeme, message = generer.call_args.args
        self.assertIn(SYSTEME_REPONSE, systeme)
        self.assertIn("Respond entirely in English", systeme)
        self.assertIn(original, message)
        self.assertIn("page imprimée 229", message.casefold())
        self.assertIn("If the passages mention a topic without explaining it", systeme)
        self.assertIn("ask the student one checking question", systeme)
        self.assertIn("do not use LaTeX", systeme)

    def test_reponse_sans_passage_ne_demande_pas_de_generation(self) -> None:
        with (
            patch.dict(os.environ, {"TUTEUR_DEBUG": "0"}),
            patch("tuteur.moteur.reecrire_question", return_value="quantum entanglement"),
            patch("tuteur.moteur.rechercher", return_value=[]),
            patch("tuteur.moteur._appeler_llm") as generer,
        ):
            reponse = repondre("Explain quantum entanglement.")

        self.assertIn("I don't know", reponse)
        generer.assert_not_called()

    def test_langue_rw_et_tentatives_sont_transmises_au_prompt(self) -> None:
        passage_exercice = Passage("Calculate the image distance.", "Unit 1", "Thin lenses", 27, "exercice")
        resultat = Resultat(passage_exercice, 0.03, 0.82)
        with (
            patch.dict(os.environ, {"TUTEUR_DEBUG": "0"}),
            patch("tuteur.moteur.reecrire_question", return_value="image distance calculation"),
            patch("tuteur.moteur.rechercher", return_value=[resultat]),
            patch("tuteur.moteur._appeler_llm", return_value="Inama ni ugukoresha formula.") as generer,
        ):
            reponse = repondre("Calculate the image distance.", langue="rw", tentatives=1)

        self.assertEqual(reponse, "Inama ni ugukoresha formula.\nSource : p. 27")
        systeme, message = generer.call_args.args
        self.assertIn("Respond entirely in Kinyarwanda", systeme)
        self.assertIn("Never answer in French", systeme)
        self.assertIn("give a hint first", systeme)
        self.assertIn("until the student has made two attempts", systeme)
        self.assertIn("Student attempts made so far: 1", message)
        self.assertIn("provide only a hint", message)

    def test_langue_invalide_ou_tentatives_negatives_sont_refusees(self) -> None:
        with self.assertRaises(ValueError):
            repondre("What is force?", langue="fr")
        with self.assertRaises(ValueError):
            repondre("What is force?", tentatives=-1)

    def test_french_question_choisit_exception_francaise(self) -> None:
        with (
            patch.dict(os.environ, {"TUTEUR_DEBUG": "0"}),
            patch("tuteur.moteur.reecrire_question", return_value="thin lens formula"),
            patch("tuteur.moteur.rechercher", return_value=[]),
        ):
            reponse = repondre("Quelle est la formule des lentilles ?")
        self.assertIn("Je ne sais pas", reponse)

    def test_citations_de_la_reponse_sont_limitees_aux_pages_fournies(self) -> None:
        passage = Passage("The thin lens formula is 1/u + 1/v = 1/f.", "Unit 1", "Thin lenses", 27)
        resultat = Resultat(passage, 0.03, 0.82)
        with (
            patch.dict(os.environ, {"TUTEUR_DEBUG": "0"}),
            patch("tuteur.moteur.reecrire_question", return_value="thin lens formula"),
            patch("tuteur.moteur.rechercher", return_value=[resultat]),
            patch(
                "tuteur.moteur._appeler_llm",
                return_value="The formula is 1/u + 1/v = 1/f [p. 27]. Also see [p. 999].",
            ),
        ):
            reponse = repondre("What is the thin lens formula?")

        self.assertEqual(_pages_citees(reponse), {27})

    def test_reponse_sans_citation_ajoute_la_source_du_meilleur_passage(self) -> None:
        passage = Passage("The first law describes energy conservation.", "Unit 3", "Thermodynamics", 342)
        resultat = Resultat(passage, 0.03, 0.82)
        with (
            patch.dict(os.environ, {"TUTEUR_DEBUG": "0"}),
            patch("tuteur.moteur.reecrire_question", return_value="first law thermodynamics"),
            patch("tuteur.moteur.rechercher", return_value=[resultat]),
            patch("tuteur.moteur._appeler_llm", return_value="The first law states that energy is conserved."),
        ):
            reponse = repondre("Explain the first law of thermodynamics.")

        self.assertEqual(
            reponse,
            "The first law states that energy is conserved.\nSource : p. 342",
        )

    def test_debug_affiche_scores_pages_seuil_et_refus_llm(self) -> None:
        resultat = Resultat(
            Passage("Image distance is found using the lens formula.", "Unit 1", "Thin lenses", 27),
            0.03,
            0.81,
        )

        def rechercher_simulee(
            question: str, k: int = 4, *, details: dict[str, float] | None = None
        ) -> list[Resultat]:
            if details is not None:
                details["meilleur_score_embeddings"] = (
                    0.43 if question == "original query" else 0.81
                )
            return [resultat] if question == "rewritten query" else []

        sortie = StringIO()
        with (
            patch.dict(os.environ, {"TUTEUR_DEBUG": "1", "SEUIL_SIMILARITE": "0.60"}),
            patch("tuteur.moteur.reecrire_question", return_value="rewritten query"),
            patch("tuteur.moteur.rechercher", side_effect=rechercher_simulee),
            patch("tuteur.moteur._appeler_llm", return_value="Je ne sais pas : le passage ne donne pas l'explication."),
            redirect_stdout(sortie),
        ):
            reponse = repondre("original query")

        self.assertIn("Je ne sais pas", reponse)
        self.assertIn("Question réécrite : rewritten query", sortie.getvalue())
        self.assertIn("avant réécriture : 0.4300", sortie.getvalue())
        self.assertIn("après réécriture : 0.8100", sortie.getvalue())
        self.assertIn("Seuil SEUIL_SIMILARITE : 0.6000", sortie.getvalue())
        self.assertIn("Pages envoyées au LLM : 27", sortie.getvalue())
        self.assertIn("refus décidé par le LLM", sortie.getvalue())

    def test_debug_rapporte_refus_pour_score_sous_seuil(self) -> None:
        sortie = StringIO()

        def rechercher_sous_seuil(
            question: str, k: int = 4, *, details: dict[str, float] | None = None
        ) -> list[Resultat]:
            if details is not None:
                details["meilleur_score_embeddings"] = 0.2
            return []

        with (
            patch.dict(os.environ, {"TUTEUR_DEBUG": "1", "SEUIL_SIMILARITE": "0.60"}),
            patch("tuteur.moteur.reecrire_question", return_value="rewritten query"),
            patch("tuteur.moteur.rechercher", side_effect=rechercher_sous_seuil),
            redirect_stdout(sortie),
        ):
            reponse = repondre("original query")

        self.assertIn("I don't know", reponse)
        self.assertIn("score d'embeddings sous le seuil", sortie.getvalue())
        self.assertIn("Pages envoyées au LLM : aucune", sortie.getvalue())


if __name__ == "__main__":
    unittest.main()
