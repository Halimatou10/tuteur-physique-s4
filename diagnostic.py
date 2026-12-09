"""Affiche les meilleurs passages trouvés pour les questions de diagnostic."""

import os

from main import charger_env, chemin_du_manuel
from tuteur.manuel import extraire_passages
from tuteur.moteur import initialiser_index, rechercher

QUESTIONS = [
    "State Kirchhoff's current law.",
    "What is the thin lens formula?",
    "Explain the first law of thermodynamics.",
    "How do I calculate the image distance of a convex lens?",
]


def main() -> None:
    """Prépare l'index puis affiche jusqu'à quatre résultats par question."""
    charger_env()
    os.environ["SEUIL_SIMILARITE"] = "0"

    chemin_pdf = chemin_du_manuel()
    if not chemin_pdf.is_file():
        raise FileNotFoundError(f"Manuel introuvable : {chemin_pdf}")

    passages = extraire_passages(chemin_pdf)
    initialiser_index(passages)

    for question in QUESTIONS:
        print(f"\nQuestion : {question}")
        resultats = rechercher(question, k=4)
        meilleur_score_embeddings = max(
            (resultat.score_embedding for resultat in resultats), default=None
        )
        if meilleur_score_embeddings is None:
            print("Meilleur score embeddings : aucun résultat retourné")
        else:
            print(f"Meilleur score embeddings : {meilleur_score_embeddings:.4f}")
        if not resultats:
            print("Aucun résultat.")
            continue

        for rang, resultat in enumerate(resultats, start=1):
            passage = resultat.passage
            extrait = passage.texte[:120].replace("\n", " ")
            print(
                f"{rang}. score={resultat.score:.4f} | page imprimée={passage.page} "
                f"| section={passage.section} | {extrait}"
            )


if __name__ == "__main__":
    main()
