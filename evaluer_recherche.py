"""Évalue le moteur de recherche sur le jeu de questions local."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from main import charger_env
from tuteur.moteur import Resultat, rechercher

RACINE_PROJET = Path(__file__).resolve().parent
CHEMIN_EVALUATION = RACINE_PROJET / "data" / "eval_recherche.json"


@dataclass(frozen=True)
class EvaluationQuestion:
    """Mesures de réussite pour une question du jeu d'évaluation."""

    pages: list[int]
    score_meilleur: float | None
    reussite_top4: bool | None = None
    reussite_rang1: bool | None = None
    refus_correct: bool | None = None


def calculer_resultat(
    question: dict[str, Any], resultats: list[Resultat]
) -> EvaluationQuestion:
    """Calcule les métriques d'une question à partir des résultats du moteur."""
    pages = [resultat.passage.page for resultat in resultats]
    score_meilleur = resultats[0].score if resultats else None

    if question.get("attendu") == "refus":
        return EvaluationQuestion(
            pages=pages,
            score_meilleur=score_meilleur,
            refus_correct=not resultats,
        )

    page_min = int(question["page_min"])
    page_max = int(question["page_max"])
    return EvaluationQuestion(
        pages=pages,
        score_meilleur=score_meilleur,
        reussite_top4=any(page_min <= page <= page_max for page in pages),
        reussite_rang1=bool(pages and page_min <= pages[0] <= page_max),
    )


def _afficher_resultat(question: dict[str, Any], evaluation: EvaluationQuestion) -> None:
    """Affiche une ligne de résultat avec les pages et le score fusionné."""
    if evaluation.refus_correct is not None:
        statut = "refus : OK" if evaluation.refus_correct else "refus : ÉCHEC"
    else:
        statut = "rang 1 : OK" if evaluation.reussite_rang1 else "rang 1 : ÉCHEC"
    pages = ", ".join(map(str, evaluation.pages)) if evaluation.pages else "aucune"
    score = (
        f"{evaluation.score_meilleur:.4f}"
        if evaluation.score_meilleur is not None
        else "—"
    )
    print(
        f"{statut} | {question['question']} | pages : {pages} "
        f"| meilleur score : {score}"
    )


def evaluer(questions: list[dict[str, Any]]) -> None:
    """Exécute rechercher(question, k=4) pour chaque entrée et affiche les totaux."""
    evaluations: list[tuple[dict[str, Any], EvaluationQuestion]] = []
    for question in questions:
        resultats = rechercher(question["question"], k=4)
        evaluation = calculer_resultat(question, resultats)
        evaluations.append((question, evaluation))
        _afficher_resultat(question, evaluation)

    questions_avec_pages = [
        evaluation
        for question, evaluation in evaluations
        if question.get("attendu") != "refus"
    ]
    questions_refus = [
        evaluation
        for question, evaluation in evaluations
        if question.get("attendu") == "refus"
    ]
    top4 = sum(evaluation.reussite_top4 is True for evaluation in questions_avec_pages)
    rang1 = sum(evaluation.reussite_rang1 is True for evaluation in questions_avec_pages)
    refus = sum(evaluation.refus_correct is True for evaluation in questions_refus)

    print(f"Réussite top 4 : {top4}/{len(questions_avec_pages)}")
    print(f"Réussite rang 1 : {rang1}/{len(questions_avec_pages)}")
    print(f"Refus corrects : {refus}/{len(questions_refus)}")


def main() -> None:
    """Charge l'environnement et le jeu d'évaluation, puis lance l'évaluation."""
    charger_env()
    questions = json.loads(CHEMIN_EVALUATION.read_text(encoding="utf-8"))
    evaluer(questions)


if __name__ == "__main__":
    main()
