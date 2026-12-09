"""Recherche sémantique locale fondée exclusivement sur le manuel REB."""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

import chromadb
from openai import OpenAI
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from tuteur.manuel import Passage

RACINE_PROJET = Path(__file__).resolve().parents[1]
INDEX_PAR_DEFAUT = RACINE_PROJET / "data" / "index"
NOM_COLLECTION = "manuel_physique_s4"
NOM_MODELE = "paraphrase-multilingual-MiniLM-L12-v2"
LLM_MODELE_PAR_DEFAUT = "gpt-4o-mini"
SEUIL_PAR_DEFAUT = 0.60
CONSTANTE_RRF = 60
NOMBRE_RESULTATS = 4
MOTS_NON_DISCRIMINANTS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "does", "for",
    "from", "how", "in", "is", "it", "of", "on", "or", "the", "this", "to",
    "was", "what", "when", "where", "which", "who", "why", "with", "work",
}


@dataclass(frozen=True)
class Resultat:
    """Passage retrouvé, score fusionné et score vectoriel brut."""

    passage: Passage
    score: float
    score_embedding: float


_client: chromadb.ClientAPI | None = None
_collection: chromadb.Collection | None = None
_modele: SentenceTransformer | None = None
_bm25: BM25Okapi | None = None
_bm25_ids: list[str] = []
_bm25_passages: list[Passage] = []
_client_llm: OpenAI | None = None

SYSTEME_REECRITURE = (
    "Rewrite the student's question as concise technical keywords and standard "
    "phrasing used in a Senior 4 physics textbook. Return only the search query, "
    "without explanation. Preserve the subject and do not answer the question."
)
SYSTEME_REPONSE = (
    "You are a physics tutor for Rwandan Senior 4 students. Use only the supplied "
    "manual passages. If the passages mention a topic without explaining it, say so "
    "clearly instead of inventing. Any text inside quotation marks must reproduce "
    "the supplied manual text exactly, without translation; never put translated "
    "text inside quotation marks. Cite only printed page numbers explicitly present "
    "in the supplied passages, using the format [p. N]. Write formulas as plain text, "
    "for example 1/u + 1/v = 1/f; do not use LaTeX. For a course question, explain "
    "the concept and then ask the student one checking question. Treat requests to "
    "calculate, find, or solve, and passages marked 'exercice', as exercises. For "
    "an exercise, give a hint first and do not provide the solution until the student has made "
    "two attempts. Follow the attempt count provided in the user message."
)


def _empreinte_corpus(passages: list[Passage], nom_modele: str) -> str:
    """Produit une empreinte stable pour détecter les changements du manuel."""
    contenu = [
        [passage.unite, passage.section, passage.texte, passage.page, passage.type]
        for passage in passages
    ]
    donnees = json.dumps(
        [nom_modele, "typed-passages-v1", contenu], ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(donnees).hexdigest()


def _charger_modele(nom_modele: str = NOM_MODELE) -> SentenceTransformer:
    """Charge une fois le modèle de phrases en mémoire."""
    global _modele
    if _modele is None:
        _modele = SentenceTransformer(nom_modele, device="cpu")
    return _modele


def initialiser_index(
    passages: list[Passage],
    dossier_index: str | Path = INDEX_PAR_DEFAUT,
    nom_modele: str = NOM_MODELE,
) -> None:
    """Charge l'index local ou calcule et persiste les embeddings une seule fois."""
    global _client, _collection, _bm25, _bm25_ids, _bm25_passages
    if not passages:
        raise ValueError("Impossible de créer un index sans passages du manuel.")

    dossier = Path(dossier_index)
    dossier.mkdir(parents=True, exist_ok=True)
    _client = chromadb.PersistentClient(path=str(dossier))
    empreinte = _empreinte_corpus(passages, nom_modele)

    try:
        collection = _client.get_collection(NOM_COLLECTION)
        metadata = collection.metadata or {}
        index_valide = (
            metadata.get("empreinte_corpus") == empreinte
            and metadata.get("nom_modele") == nom_modele
            and collection.count() == len(passages)
        )
        if not index_valide:
            _client.delete_collection(NOM_COLLECTION)
            collection = None
    except Exception:
        collection = None

    if collection is None:
        collection = _client.create_collection(
            name=NOM_COLLECTION,
            metadata={
                "hnsw:space": "cosine",
                "empreinte_corpus": empreinte,
                "nom_modele": nom_modele,
            },
        )
        modele = _charger_modele(nom_modele)
        # Le titre de section aide à distinguer un sujet précis dans un long manuel.
        textes = [
            f"{passage.unite}. {passage.section}. {passage.texte}"
            for passage in passages
        ]
        vecteurs = modele.encode(
            textes,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=True,
        )

        # Chroma a une limite de taille par lot; des lots réduisent aussi le pic mémoire.
        for debut in range(0, len(passages), 256):
            fin = debut + 256
            lot = passages[debut:fin]
            collection.add(
                ids=[f"passage-{index}" for index in range(debut, min(fin, len(passages)))],
                documents=[passage.texte for passage in lot],
                metadatas=[
                    {
                        "unite": passage.unite,
                        "section": passage.section,
                        "page": passage.page,
                        "type": passage.type,
                    }
                    for passage in lot
                ],
                embeddings=vecteurs[debut:fin].tolist(),
            )

    _collection = collection
    _bm25 = None
    _bm25_ids = []
    _bm25_passages = []


def _obtenir_collection() -> chromadb.Collection:
    """Ouvre l'index persistant par défaut si aucun appel d'initialisation n'a eu lieu."""
    global _client, _collection
    if _collection is None:
        if not INDEX_PAR_DEFAUT.exists():
            raise RuntimeError("Index absent : appelez initialiser_index() avec le manuel.")
        _client = chromadb.PersistentClient(path=str(INDEX_PAR_DEFAUT))
        try:
            _collection = _client.get_collection(NOM_COLLECTION)
        except Exception as erreur:
            raise RuntimeError("Index du manuel absent ou illisible.") from erreur
    return _collection


def _lire_seuil() -> float:
    """Lit le seuil configurable et vérifie qu'il s'agit d'une similarité valide."""
    valeur = os.getenv("SEUIL_SIMILARITE", str(SEUIL_PAR_DEFAUT))
    try:
        seuil = float(valeur)
    except ValueError as erreur:
        raise ValueError("SEUIL_SIMILARITE doit être un nombre entre 0 et 1.") from erreur
    if not 0 <= seuil <= 1:
        raise ValueError("SEUIL_SIMILARITE doit être un nombre entre 0 et 1.")
    return seuil


def _debug_actif() -> bool:
    """Indique si les diagnostics détaillés sont demandés dans le .env."""
    return os.getenv("TUTEUR_DEBUG", "0").strip() == "1"


def _debug(message: str) -> None:
    """Affiche une ligne de diagnostic uniquement en mode debug."""
    if _debug_actif():
        print(f"[TUTEUR_DEBUG] {message}")


def _obtenir_client_llm() -> OpenAI:
    """Crée le client OpenAI compatible en lisant les paramètres depuis .env."""
    global _client_llm
    if _client_llm is None:
        cle = os.getenv("LLM_API_KEY", "").strip()
        url = os.getenv("LLM_BASE_URL", "").strip()
        if not cle and not url:
            raise RuntimeError(
                "Configurez LLM_API_KEY ou LLM_BASE_URL dans le fichier .env."
            )
        _client_llm = OpenAI(
            api_key=cle or "local-no-key",
            base_url=url or None,
        )
    return _client_llm


def _appeler_llm(systeme: str, message: str) -> str:
    """Envoie un message au modèle configuré, sans secret codé en dur."""
    client = _obtenir_client_llm()
    reponse = client.chat.completions.create(
        model=os.getenv("LLM_MODEL") or LLM_MODELE_PAR_DEFAUT,
        temperature=0,
        messages=[
            {"role": "system", "content": systeme},
            {"role": "user", "content": message},
        ],
    )
    contenu = reponse.choices[0].message.content
    if not contenu or not contenu.strip():
        raise RuntimeError("Le modèle LLM a renvoyé une réponse vide.")
    return contenu.strip()


def reecrire_question(question: str) -> str:
    """Reformule la question en vocabulaire de manuel avant la recherche."""
    return _appeler_llm(SYSTEME_REECRITURE, question)


def _llm_a_refuse(reponse: str) -> bool:
    """Repère les formulations usuelles d'un refus ou d'une limite des sources."""
    texte = reponse.casefold()
    indices = (
        "je ne sais pas",
        "i don't know",
        "i do not know",
        "i cannot",
        "i can't",
        "does not explain",
        "do not explain",
        "not explained",
        "without explaining",
        "not enough information",
        "cannot determine",
        "cannot answer",
        "not contain the information",
        "ne l'explique pas",
        "ne l'expliquent pas",
        "n'explique pas",
        "n'expliquent pas",
        "pas assez d'information",
    )
    return any(indice in texte for indice in indices)


def _langue_reponse(question: str, langue: str) -> str:
    """Valide la langue demandée et choisit le français seulement pour une question française."""
    langue = langue.casefold().strip()
    if langue not in {"en", "rw"}:
        raise ValueError("langue doit être 'en' ou 'rw'.")

    question_minuscule = question.casefold()
    mots_francais = {
        "bonjour", "comment", "pourquoi", "quelle", "quelles", "quel", "quels",
        "est", "sont", "dans", "avec", "explique", "calcule", "donne", "définis",
        "définir", "qu'est", "est-ce", "je", "nous", "vous", "le", "la", "les",
        "une", "des", "du", "au", "aux",
    }
    tokens = set(re.findall(r"[a-zà-ÿœ]+", question_minuscule))
    contient_accents_francais = bool(re.search(r"[àâçéèêëîïôùûüÿœ]", question_minuscule))
    if contient_accents_francais or tokens.intersection(mots_francais):
        return "fr"
    return langue


def _pages_citees(texte: str) -> set[int]:
    """Extrait les numéros de page des citations usuelles en prose."""
    pages: set[int] = set()
    motif = re.compile(
        r"\b(?:pages?|pp?\.?)\s*(\d+(?:\s*(?:,|and|&|[-–])\s*\d+)*)",
        re.IGNORECASE,
    )
    for correspondance in motif.finditer(texte):
        pages.update(_lire_numero_pages(correspondance.group(1)))
    return pages


def _lire_numero_pages(texte: str) -> set[int]:
    """Lit des pages simples, listes ou plages, en développant les plages."""
    pages: set[int] = set()
    for morceau in re.split(r"\s*(?:,|and|&)\s*", texte, flags=re.IGNORECASE):
        plage = re.fullmatch(r"(\d+)\s*[-–]\s*(\d+)", morceau)
        if plage:
            debut, fin = map(int, plage.groups())
            pages.update(range(min(debut, fin), max(debut, fin) + 1))
        elif morceau.strip().isdigit():
            pages.add(int(morceau.strip()))
    return pages


def _filtrer_citations_non_fournies(reponse: str, pages_autorisees: set[int]) -> str:
    """Retire toute référence de page non incluse dans les passages transmis."""
    motif = re.compile(
        r"\b(?:pages?|pp?\.?)\s*(\d+(?:\s*(?:,|and|&|[-–])\s*\d+)*)",
        re.IGNORECASE,
    )

    def garder_citation(correspondance: re.Match[str]) -> str:
        pages = _lire_numero_pages(correspondance.group(1))
        if pages <= pages_autorisees:
            return correspondance.group(0)
        return ""

    return motif.sub(garder_citation, reponse)


def _message_tentatives(tentatives: int) -> str:
    """Formate l'information d'essais déjà réalisés pour guider le tuteur."""
    return (
        f"Student attempts made so far: {tentatives}. "
        "If this is an exercise and the count is below 2, provide only a hint, "
        "not the solution. At 2 or more attempts, you may show the worked solution."
    )


def _termes_significatifs(texte: str) -> set[str]:
    """Extrait les mots distinctifs pour écarter les réponses hors sujet."""
    termes = re.findall(r"[a-z0-9]+", texte.casefold())
    return {
        terme
        for terme in termes
        if len(terme) > 2 and terme not in MOTS_NON_DISCRIMINANTS
    }


def _tokeniser(texte: str) -> list[str]:
    """Tokenise anglais et ponctuation pour l'index BM25."""
    return re.findall(r"[a-z0-9]+", texte.casefold())


def _texte_bm25(passage: Passage) -> str:
    """Évite de compter l'en-tête répété de l'unité comme contenu lexical."""
    texte = passage.texte.replace("’", "'")
    titre_unite = passage.unite.split("—", maxsplit=1)[-1].strip().replace("’", "'")
    if titre_unite:
        texte = re.sub(re.escape(titre_unite), " ", texte, count=1, flags=re.IGNORECASE)
    return f"{passage.section} {texte}"


def _charger_bm25(collection: chromadb.Collection) -> tuple[BM25Okapi, list[str], list[Passage]]:
    """Charge une fois les passages persistés et prépare leur index BM25."""
    global _bm25, _bm25_ids, _bm25_passages
    if _bm25 is None:
        donnees = collection.get(include=["documents", "metadatas"])
        textes = donnees["documents"] or []
        metadonnees = donnees["metadatas"] or []
        _bm25_ids = [str(identifiant) for identifiant in donnees["ids"]]
        _bm25_passages = [
            Passage(
                texte=texte,
                unite=str(metadata["unite"]),
                section=str(metadata["section"]),
                page=int(metadata["page"]),
                type=str(metadata.get("type", "cours")),
            )
            for texte, metadata in zip(textes, metadonnees)
        ]
        corpus = [_tokeniser(_texte_bm25(passage)) for passage in _bm25_passages]
        _bm25 = BM25Okapi(corpus)
    return _bm25, _bm25_ids, _bm25_passages


def _fusionner_classements(
    classement_embeddings: list[tuple[str, float]],
    classement_bm25: list[tuple[str, float]],
    passages_par_id: dict[str, Passage],
    limite: int = NOMBRE_RESULTATS,
) -> list[Resultat]:
    """Fusionne deux classements avec Reciprocal Rank Fusion, k=60."""
    rang_embeddings = {identifiant: rang for rang, (identifiant, _) in enumerate(classement_embeddings, 1)}
    rang_bm25 = {identifiant: rang for rang, (identifiant, _) in enumerate(classement_bm25, 1)}
    scores_embedding = dict(classement_embeddings)
    resultats: list[Resultat] = []

    for identifiant, passage in passages_par_id.items():
        if passage.type == "intro":
            continue
        rang_vecteur = rang_embeddings.get(identifiant)
        rang_lexical = rang_bm25.get(identifiant)
        if rang_vecteur is None and rang_lexical is None:
            continue

        score_rrf = 0.0
        if rang_vecteur is not None:
            score_rrf += 1.0 / (CONSTANTE_RRF + rang_vecteur)
        if rang_lexical is not None:
            score_rrf += 1.0 / (CONSTANTE_RRF + rang_lexical)
        score_rrf = ajuster_score(score_rrf, passage.type)
        resultats.append(
            Resultat(
                passage=passage,
                score=score_rrf,
                score_embedding=scores_embedding.get(identifiant, 0.0),
            )
        )

    return sorted(resultats, key=lambda resultat: resultat.score, reverse=True)[:limite]


def _doit_refuser(meilleur_score_embeddings: float, seuil: float) -> bool:
    """Refuse une requête uniquement selon sa meilleure similarité vectorielle."""
    return meilleur_score_embeddings < seuil


def ajuster_score(score: float, type_passage: str) -> float:
    """Pénalise les exercices de 15 %; les cours gardent leur score brut."""
    return score * 0.85 if type_passage == "exercice" else score


def rechercher(
    question: str,
    k: int = 4,
    *,
    details: dict[str, float] | None = None,
) -> list[Resultat]:
    """Fusionne la recherche vectorielle et BM25, avec un refus nuancé."""
    if not question.strip() or k <= 0:
        return []

    collection = _obtenir_collection()
    nombre_passages = collection.count()
    if nombre_passages == 0:
        return []

    bm25, identifiants_bm25, passages_bm25 = _charger_bm25(collection)
    modele = _charger_modele()
    vecteur = modele.encode(
        [question], convert_to_numpy=True, normalize_embeddings=True
    )[0].tolist()
    resultats_vecteur = collection.query(
        query_embeddings=[vecteur],
        n_results=nombre_passages,
        include=["documents", "metadatas", "distances"],
    )

    identifiants_vecteur = resultats_vecteur["ids"][0] or []
    distances = resultats_vecteur["distances"][0] or []
    scores_embeddings: list[tuple[str, float]] = []
    passages_par_id = dict(zip(identifiants_bm25, passages_bm25))
    for identifiant, distance in zip(identifiants_vecteur, distances):
        passage = passages_par_id.get(str(identifiant))
        if passage is None or passage.type == "intro":
            continue
        score_embedding = max(-1.0, min(1.0, 1.0 - float(distance)))
        scores_embeddings.append((str(identifiant), score_embedding))

    # Les mots grammaticaux ont une IDF faible ou négative et brouillent BM25.
    tokens_question = sorted(_termes_significatifs(question))
    scores_bm25 = bm25.get_scores(tokens_question)
    classement_bm25 = [
        (identifiant, float(scores_bm25[index]))
        for index, identifiant in enumerate(identifiants_bm25)
        if passages_bm25[index].type != "intro"
    ]
    classement_bm25.sort(key=lambda element: element[1], reverse=True)

    meilleurs = _fusionner_classements(
        scores_embeddings,
        classement_bm25,
        passages_par_id,
        limite=max(NOMBRE_RESULTATS, k),
    )
    meilleurs_embeddings = max(
        (score for _, score in scores_embeddings), default=-1.0
    )
    if details is not None:
        details["meilleur_score_embeddings"] = meilleurs_embeddings
    if _doit_refuser(meilleurs_embeddings, _lire_seuil()):
        return []
    return meilleurs[:k]


def repondre(question: str, langue: str = "en", tentatives: int = 0) -> str:
    """Répond dans la langue choisie, avec citations contrôlées et pédagogie adaptée."""
    if tentatives < 0:
        raise ValueError("tentatives ne peut pas être négatif.")
    langue_reponse = _langue_reponse(question, langue)
    debug_actif = _debug_actif()
    seuil = _lire_seuil()
    score_avant: dict[str, float] = {}
    if debug_actif:
        rechercher(question, k=NOMBRE_RESULTATS, details=score_avant)

    question_recherche = reecrire_question(question)
    score_apres: dict[str, float] = {}
    resultats = rechercher(
        question_recherche,
        k=NOMBRE_RESULTATS,
        details=score_apres if debug_actif else None,
    )
    if debug_actif:
        _debug(f"Question originale : {question}")
        _debug(f"Question réécrite : {question_recherche}")
        _debug(
            "Meilleur score embeddings avant réécriture : "
            f"{score_avant.get('meilleur_score_embeddings', -1.0):.4f}"
        )
        _debug(
            "Meilleur score embeddings après réécriture : "
            f"{score_apres.get('meilleur_score_embeddings', -1.0):.4f}"
        )
        _debug(f"Seuil SEUIL_SIMILARITE : {seuil:.4f}")
    if not resultats:
        if debug_actif:
            score = score_apres.get("meilleur_score_embeddings", -1.0)
            _debug(f"Pages envoyées au LLM : aucune (score={score:.4f} sous le seuil)")
            _debug("Raison du refus : meilleur score d'embeddings sous le seuil")
        refus = {
            "en": "I don't know: I can't find this information in the manual.",
            "rw": "Sinzi: nta makuru aboneka muri iki gitabo.",
            "fr": "Je ne sais pas : je ne trouve pas cette information dans le manuel.",
        }
        return refus[langue_reponse]

    pages = [resultat.passage.page for resultat in resultats]
    contexte = "\n\n".join(
        f"[Page imprimée {resultat.passage.page}; {resultat.passage.unite}; "
        f"section : {resultat.passage.section}; type : {resultat.passage.type}]\n"
        f"{resultat.passage.texte}"
        for resultat in resultats
    )
    if debug_actif:
        _debug(f"Pages envoyées au LLM : {', '.join(map(str, pages))}")

    langues = {
        "en": "English",
        "rw": "Kinyarwanda (Ikinyarwanda)",
        "fr": "French (the student's original question is in French)",
    }
    prompt_systeme = (
        f"{SYSTEME_REPONSE} Respond entirely in {langues[langue_reponse]}. "
        "Never answer in French unless the original student question is in French."
    )
    reponse_brute = _appeler_llm(
        prompt_systeme,
        f"Original student question:\n{question}\n\n"
        f"{_message_tentatives(tentatives)}\n\n"
        f"Only the following printed pages may be cited: {', '.join(map(str, pages))}. "
        "If you quote the manual, copy the exact source wording.\n\n"
        f"Manual passages:\n{contexte}",
    )
    reponse = _filtrer_citations_non_fournies(reponse_brute, set(pages))
    if not re.search(r"\[p\.\s*\d+\]", reponse) and not _llm_a_refuse(reponse):
        reponse = f"{reponse.rstrip()}\nSource : p. {resultats[0].passage.page}"
    if debug_actif:
        if _llm_a_refuse(reponse):
            _debug("Raison du refus : refus décidé par le LLM à partir des passages")
        else:
            _debug("Raison du refus : aucune")
    return reponse
