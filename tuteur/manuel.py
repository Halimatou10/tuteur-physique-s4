"""Extraction du manuel REB et conservation des métadonnées de source."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

DECALAGE_PAGES_PDF = 6
PAGES_TABLE_DES_MATIERES = 5
TAILLE_PASSAGE = 900
MINIMUM_MOTS_PASSAGE = 60


@dataclass(frozen=True)
class Passage:
    """Extrait du manuel, avec sa provenance complète."""

    texte: str
    unite: str
    section: str
    page: int
    type: str = "cours"


@dataclass(frozen=True)
class EntreeTable:
    """Un titre et sa page imprimée, relevés dans la table des matières."""

    page: int
    unite: str
    section: str
    est_unite: bool = False


def analyser_table_des_matieres(textes: list[str]) -> list[EntreeTable]:
    """Récupère les unités et sections à partir des cinq pages de sommaire."""
    entrees: list[EntreeTable] = []
    lignes = "\n".join(textes).splitlines()
    ligne_en_cours = ""
    unite_courante = "Introduction"

    for ligne in lignes:
        ligne = ligne.strip()
        if (
            not ligne
            or ligne in {"Contents", "Table of Contents"}
            or ligne == "Physics for Rwanda Secondary Schools Book 4"
            or ligne.isdigit()
            or re.fullmatch(r"[ivxlcdm]+", ligne, re.IGNORECASE)
        ):
            continue
        ligne_en_cours = f"{ligne_en_cours} {ligne}".strip()
        correspondance = re.match(r"^(.*?)\.{3,}\s*(\d{1,3})\s*$", ligne_en_cours)
        if not correspondance:
            continue

        titre = re.sub(r"\s+", " ", correspondance.group(1)).strip()
        page = int(correspondance.group(2))
        ligne_en_cours = ""
        unite = re.match(r"Unit\s+(\d+)\s+(.+)", titre, re.IGNORECASE)
        if unite:
            unite_courante = f"Unité {unite.group(1)} — {unite.group(2).strip()}"
            entrees.append(EntreeTable(page, unite_courante, unite_courante, True))
        elif titre and not re.fullmatch(r"[ivxlcdm]+", titre, re.IGNORECASE):
            entrees.append(EntreeTable(page, unite_courante, titre))

    return sorted(entrees, key=lambda entree: entree.page)


def trouver_metadonnees(page: int, entrees: list[EntreeTable]) -> tuple[str, str]:
    """Associe la page à la dernière entrée de sommaire antérieure ou égale."""
    disponibles = [entree for entree in entrees if entree.page <= page]
    unite = "Introduction"
    section = "Introduction"
    for entree in disponibles:
        unite = entree.unite
        section = entree.section
    return unite, section


def decouper_en_passages(texte: str, taille: int = TAILLE_PASSAGE) -> list[str]:
    """Nettoie une page puis la découpe sans traverser ses limites."""
    lignes = []
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.isdigit():
            continue
        if ligne == "Physics for Rwanda Secondary Schools Book 4":
            continue
        lignes.append(ligne)

    propre = re.sub(r"\s+", " ", " ".join(lignes)).strip()
    if not propre:
        return []

    passages: list[str] = []
    while propre:
        if len(propre) <= taille:
            passages.append(propre)
            break
        fin = propre.rfind(" ", 0, taille)
        if fin < taille // 2:
            fin = taille
        passages.append(propre[:fin].strip())
        propre = propre[fin:].strip()
    return passages


def determiner_type_passage(texte: str) -> str:
    """Classe un passage en introduction, exercice ou contenu de cours."""
    texte_minuscule = texte.casefold()
    if "key unit competence" in texte_minuscule or "my goals" in texte_minuscule:
        return "intro"

    if re.search(r"\b(solution|find the|calculate)\b", texte_minuscule):
        return "exercice"

    # Les numéros doivent apparaître en tête d'une phrase ou après un saut.
    questions_numerotees = re.findall(r"(?<!\w)\d{1,2}\.\s+(?=[A-Z(])", texte)
    phrases = re.findall(r"[^.!?]+[.!?]?", texte)
    if len(questions_numerotees) >= 2 and len(questions_numerotees) >= len(phrases) / 2:
        return "exercice"
    return "cours"


def fusionner_passages_courts(
    passages: list[Passage], minimum_mots: int = MINIMUM_MOTS_PASSAGE
) -> list[Passage]:
    """Fusionne les passages trop courts avec un voisin de la même section."""
    resultat = list(passages)
    position = 0

    while position < len(resultat):
        passage = resultat[position]
        if len(passage.texte.split()) >= minimum_mots:
            position += 1
            continue

        if position > 0:
            precedent = resultat[position - 1]
            meme_section = (
                precedent.unite == passage.unite
                and precedent.section == passage.section
            )
            if meme_section:
                texte_fusionne = f"{precedent.texte} {passage.texte}".strip()
                resultat[position - 1] = Passage(
                    texte=texte_fusionne,
                    unite=precedent.unite,
                    section=precedent.section,
                    page=precedent.page,
                    type=determiner_type_passage(texte_fusionne),
                )
                resultat.pop(position)
                position = max(0, position - 1)
                continue

        if position + 1 < len(resultat):
            suivant = resultat[position + 1]
            meme_section = (
                suivant.unite == passage.unite
                and suivant.section == passage.section
            )
            if meme_section:
                texte_fusionne = f"{passage.texte} {suivant.texte}".strip()
                resultat[position] = Passage(
                    texte=texte_fusionne,
                    unite=passage.unite,
                    section=passage.section,
                    page=passage.page,
                    type=determiner_type_passage(texte_fusionne),
                )
                resultat.pop(position + 1)
                continue

        # Seul un passage isolé ou le dernier passage d'une section peut rester court.
        position += 1

    return resultat


def extraire_passages(chemin_pdf: str | Path) -> list[Passage]:
    """Extrait le PDF en passages, avec page imprimée = page PDF - 6."""
    lecteur = PdfReader(str(chemin_pdf))
    # Les pages 1 et 2 du PDF sont la couverture et les mentions légales.
    debut_sommaire = min(2, len(lecteur.pages))
    fin_sommaire = min(PAGES_TABLE_DES_MATIERES, len(lecteur.pages))
    textes_sommaire = [
        lecteur.pages[index].extract_text() or ""
        for index in range(debut_sommaire, fin_sommaire)
    ]
    table = analyser_table_des_matieres(textes_sommaire)
    passages: list[Passage] = []

    for numero_pdf, page_pdf in enumerate(lecteur.pages, start=1):
        numero_imprime = numero_pdf - DECALAGE_PAGES_PDF
        if numero_imprime < 1:
            continue
        texte_page = page_pdf.extract_text() or ""
        unite, section = trouver_metadonnees(numero_imprime, table)
        for texte in decouper_en_passages(texte_page):
            type_passage = determiner_type_passage(texte)
            passages.append(
                Passage(texte, unite, section, numero_imprime, type_passage)
            )

    return fusionner_passages_courts(passages)
