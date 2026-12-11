# Tuteur de physique Senior 4

Tuteur IA qui répond aux questions de physique de Senior 4 à partir du manuel REB « Physics for Rwanda Secondary Schools, Learner's Book 4 ». Les réponses ne s'appuient que sur les passages du manuel, citent la page imprimée et refusent de répondre lorsque l'information n'y figure pas.

Projet réalisé dans le cadre du test technique du fellowship « AI for education in Rwanda » (Digital Umuganda et IndabaX Cameroon).

## Liens

- Démonstration vidéo : https://drive.google.com/file/d/1j52AWsD_eCFRaxuf_huX3d6I4p8z-DrF/view?usp=sharing
- Profil Hugging Face : https://huggingface.co/Halimatou20

## Statut

Réalisé :
- extraction du manuel (421 pages, 12 unités) en 618 passages, avec unité, section et page imprimée (page PDF − 6) ;
- recherche sémantique par embeddings multilingues, index Chroma persistant, réécriture de la question par le LLM ;
- refus lorsque le meilleur score est sous le seuil ;
- réponses en anglais, et en kinyarwanda sur demande ;
- interface web (FastAPI) ;
- 34 tests automatiques ;
- évaluation sur 17 questions (`evaluer_recherche.py`) ;
- mémo d'évaluation (`docs/memo.md`) et schéma d'architecture (`docs/architecture.md`).

Non réalisé :
- déploiement en ligne (l'application tourne en local) ;
- application mobile ou PWA hors ligne ;
- estimation de coût et de latence pour 10 000 élèves ;
- comparaison de trois modèles ;
- validation du kinyarwanda par un locuteur natif ;
- évaluation par deux enseignants.

## Installation

Python 3.11 est requis.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Manuel

Le manuel n'est pas inclus dans le dépôt. Télécharge le PDF « Physics for Rwanda Secondary Schools, Learner's Book 4 » sur elearning.reb.rw, puis place-le dans `data/` sous le nom `S4_Physics_SB.pdf`.

Le manuel a été versionné par erreur dans les premiers commits du dépôt de travail. Ce dépôt publié a été recréé à partir de la version finale, sans le manuel ni son historique.

## Configuration

Copie `.env.example` en `.env`, puis renseigne :

- `LLM_API_KEY` : clé du fournisseur LLM (OpenRouter).
- `LLM_MODEL` et `LLM_BASE_URL` : modèle et adresse du fournisseur (voir `.env.example`).
- `SEUIL_SIMILARITE` : score d'embeddings minimal (valeur par défaut `0.60`). En dessous, la question est refusée. La valeur `0.50` a été retenue pendant les tests.
- `TUTEUR_DEBUG` : `1` affiche le diagnostic de recherche, `0` pour l'utilisation normale.

La première exécution télécharge le modèle d'embeddings multilingue (connexion internet nécessaire) et construit l'index dans `data/index/`. Les exécutions suivantes réutilisent cet index.

## Lancement

```bash
python -m uvicorn app:app
```

Puis ouvre http://127.0.0.1:8000. Les réponses nécessitent une clé LLM valide.

## Tests et évaluation

```bash
python -m unittest discover -v
python evaluer_recherche.py
```

Le script d'évaluation lit `data/eval_recherche.json` (17 questions : 13 du manuel avec pages attendues, 4 hors manuel avec refus attendu).

## Résultats mesurés

Mesure du 8 décembre 2026, sur 17 questions :

- top 4 : 13/13 sur les questions du manuel (plages de pages larges) ;
- rang 1 : 10/13 ;
- refus : 4/4 sur 4 questions hors manuel.

La plage de Kepler a été corrigée après une première mesure (9/13 avant, 10/13 après). Le chiffre de 10/13 est donc optimiste. Détails dans `docs/memo.md`.

## Limites connues

- La page citée est parfois celle du passage le mieux classé, et non celle de la phrase exacte (par exemple, la formule des lentilles est citée p. 27 ou 28 au lieu de p. 25).
- Les réponses peuvent varier légèrement d'une exécution à l'autre.
- Le kinyarwanda n'a pas été évalué par un locuteur natif : les réponses sont à considérer comme un brouillon.
- L'évaluation porte sur un petit jeu de 17 questions, écrit par la même personne que le programme. Les résultats ne sont pas une mesure générale.
- Un seul manuel, une seule matière, un seul niveau.
-Le tuteur ne détecte pas les messages de détresse ou de mise en danger : il ne prévoit pas de réponse de sécurité. Il ne doit pas être utilisé par des élèves sans encadrement adulte.