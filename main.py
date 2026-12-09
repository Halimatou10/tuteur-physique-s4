"""Point d'entrée de l'interface en ligne de commande."""

from __future__ import annotations

import os
from pathlib import Path

from tuteur.manuel import extraire_passages
from tuteur.moteur import initialiser_index, repondre

RACINE_PROJET = Path(__file__).resolve().parent


def charger_env(chemin: Path | None = None) -> None:
    """Charge simplement les variables d'un fichier .env sans dépendance."""
    fichier = chemin or RACINE_PROJET / ".env"
    if not fichier.exists():
        return
    for ligne in fichier.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, valeur = ligne.split("=", 1)
        valeur = valeur.strip().strip("\"'")
        os.environ.setdefault(cle.strip(), valeur)


def chemin_du_manuel() -> Path:
    """Résout le chemin configuré au format absolu ou relatif au projet."""
    chemin = Path(os.getenv("MANUAL_PATH", "data/S4_Physics_SB.pdf"))
    return chemin if chemin.is_absolute() else RACINE_PROJET / chemin


def main() -> None:
    """Lance le tuteur interactif."""
    charger_env()
    chemin_pdf = chemin_du_manuel()
    if not chemin_pdf.is_file():
        print(f"Manuel introuvable : {chemin_pdf}")
        print("Configurez MANUAL_PATH dans le fichier .env.")
        return

    passages = extraire_passages(chemin_pdf)
    initialiser_index(passages)
    print("Tuteur IA de physique S4 — basé uniquement sur le manuel REB.")
    print("Posez votre question en anglais; tapez 'quitter' pour terminer.\n")
    while True:
        question = input("Vous > ").strip()
        if question.casefold() in {"quitter", "exit", "quit"}:
            break
        if question:
            print(f"\nTuteur > {repondre(question)}\n")


if __name__ == "__main__":
    main()
