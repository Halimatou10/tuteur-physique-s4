"""Tests unitaires de l'extraction et des métadonnées du manuel."""

import unittest
from pathlib import Path

from tuteur.manuel import (
    EntreeTable,
    Passage,
    analyser_table_des_matieres,
    decouper_en_passages,
    determiner_type_passage,
    extraire_passages,
    fusionner_passages_courts,
    trouver_metadonnees,
)


class TestManuel(unittest.TestCase):
    def test_analyser_table_des_matieres_releve_unite_et_sections(self) -> None:
        textes = [
            "iii\nContents\nIntroduction ............................................................ 1\n"
            "Unit 1 Thin lenses ................................................ 4\n"
            "Types of lenses and their characteristics ................. 5\n"
            "Terms used in lenses ............................................... 8"
        ]
        entrees = analyser_table_des_matieres(textes)
        self.assertEqual(len(entrees), 4)
        self.assertEqual(entrees[0].section, "Introduction")
        self.assertEqual(entrees[1].unite, "Unité 1 — Thin lenses")
        self.assertEqual(entrees[2].section, "Types of lenses and their characteristics")
        self.assertEqual(entrees[3].page, 8)

    def test_trouver_metadonnees_utilise_la_section_la_plus_recente(self) -> None:
        entrees = [
            EntreeTable(4, "Unité 1 — Thin lenses", "Unité 1 — Thin lenses", True),
            EntreeTable(8, "Unité 1 — Thin lenses", "Terms used in lenses"),
        ]
        self.assertEqual(trouver_metadonnees(7, entrees), ("Unité 1 — Thin lenses", "Unité 1 — Thin lenses"))
        self.assertEqual(trouver_metadonnees(9, entrees), ("Unité 1 — Thin lenses", "Terms used in lenses"))

    def test_frontieres_unites_et_section_de_la_page_25(self) -> None:
        textes = [
            "Introduction ............................................................ 1\n"
            "Unit 1 Thin lenses ................................................ 4\n"
            "Types of lenses and their characteristics ................. 5\n"
            "The thin lens formula ............................................... 25",
            "Unit  3 Moments and Equilibrium of Bodies ................. 111\n"
            "Centre of gravity and center of mass ......................... 127",
            "Unit  4 Work, Energy and Power ................................ 140\n"
            "Physics for Rwanda Secondary Schools Book 4\n"
            "Unit  5 Kirchhoff's Laws and Electric Circuits .............. 187",
        ]
        entrees = analyser_table_des_matieres(textes)

        self.assertEqual(trouver_metadonnees(25, entrees), ("Unité 1 — Thin lenses", "The thin lens formula"))
        self.assertEqual(trouver_metadonnees(139, entrees), ("Unité 3 — Moments and Equilibrium of Bodies", "Centre of gravity and center of mass"))
        self.assertEqual(trouver_metadonnees(140, entrees), ("Unité 4 — Work, Energy and Power", "Unité 4 — Work, Energy and Power"))
        self.assertEqual(trouver_metadonnees(187, entrees), ("Unité 5 — Kirchhoff's Laws and Electric Circuits", "Unité 5 — Kirchhoff's Laws and Electric Circuits"))

    def test_entete_ne_devient_pas_titre_de_section(self) -> None:
        entrees = analyser_table_des_matieres([
            "Unit 4 Work, Energy and Power ................................. 140\n"
            "Physics for Rwanda Secondary Schools Book 4\n"
            "Unit 5 Kirchhoff's Laws and Electric Circuits .............. 187"
        ])
        self.assertFalse(any("Physics for Rwanda" in entree.section for entree in entrees))

    def test_decouper_en_passages_ne_depasse_pas_la_taille(self) -> None:
        passages = decouper_en_passages("alpha beta gamma delta epsilon", taille=12)
        self.assertEqual(passages, ["alpha beta", "gamma delta", "epsilon"])
        self.assertTrue(all(len(passage) <= 12 for passage in passages))

    def test_determiner_type_intro(self) -> None:
        self.assertEqual(
            determiner_type_passage("Key Unit Competence: explain motion."), "intro"
        )
        self.assertEqual(determiner_type_passage("My goals are to learn physics."), "intro")

    def test_determiner_type_exercice_et_cours(self) -> None:
        self.assertEqual(determiner_type_passage("Calculate the image distance."), "exercice")
        self.assertEqual(
            determiner_type_passage("1. Find the force. 2. Calculate the acceleration."),
            "exercice",
        )
        self.assertEqual(
            determiner_type_passage("A convex lens converges parallel rays to its focus."),
            "cours",
        )

    def test_fusion_courte_priorise_precedent_et_garde_sa_page(self) -> None:
        precedent = Passage("mot " * 60, "Unité 1", "Section A", 10, "cours")
        court = Passage("petit extrait", "Unité 1", "Section A", 11, "cours")
        suivant = Passage("suite " * 60, "Unité 1", "Section A", 12, "cours")

        fusionnes = fusionner_passages_courts([precedent, court, suivant])

        self.assertEqual(len(fusionnes), 2)
        self.assertEqual(fusionnes[0].page, 10)
        self.assertIn("petit extrait", fusionnes[0].texte)

    def test_fusion_courte_initiale_garde_la_page_du_passage_initial(self) -> None:
        initial = Passage("petit début", "Unité 1", "Section A", 20, "cours")
        voisin = Passage("mot " * 60, "Unité 1", "Section A", 21, "cours")

        fusionnes = fusionner_passages_courts([initial, voisin])

        self.assertEqual(len(fusionnes), 1)
        self.assertEqual(fusionnes[0].page, 20)
        self.assertTrue(fusionnes[0].texte.startswith("petit début"))

    def test_aucun_cours_court_sauf_en_fin_de_section(self) -> None:
        chemin_pdf = Path(__file__).resolve().parents[1] / "S4 Physics SB.pdf"
        passages = extraire_passages(chemin_pdf)

        for index, passage in enumerate(passages):
            if passage.type != "cours" or len(passage.texte.split()) >= 60:
                continue
            est_dernier_section = (
                index + 1 == len(passages)
                or passages[index + 1].unite != passage.unite
                or passages[index + 1].section != passage.section
            )
            self.assertTrue(
                est_dernier_section,
                f"Cours court non final p.{passage.page}: {passage.texte[:80]}",
            )


if __name__ == "__main__":
    unittest.main()
