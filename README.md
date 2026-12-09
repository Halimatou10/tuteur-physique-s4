# Tuteur de physique Senior 4

Tuteur IA qui répond aux questions de physique de Senior 4 à partir du manuel REB « Physics for Rwanda Secondary Schools, Learner's Book 4 ». Les réponses ne s'appuient que sur les passages du manuel et citent la page imprimée.

## Installation

Python 3.11 est requis.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Manuel

Télécharger le PDF sur elearning.reb.rw et le placer dans `data/` sous le nom `S4_Physics_SB.pdf`. Le PDF n'est pas versionné dans le dépôt.

La première exécution télécharge le modèle d'embeddings multilingue et construit l'index dans `data/index/`. Les exécutions suivantes réutilisent cet index.

## Configuration

Copier `.env.example` en `.env`, puis renseigner :

- `LLM_API_KEY` : clé du fournisseur LLM (OpenRouter). Ne jamais la mettre dans le dépôt.
- `SEUIL_SIMILARITE` : score d'embeddings minimal (valeur par défaut `0.60`). En dessous, la question est refusée. La valeur `0.50` a été retenue pendant les tests.
- `TUTEUR_DEBUG` : `1` affiche le diagnostic de recherche, `0` pour l'utilisation normale.

## Lancement

```bash
python -m uvicorn app:app
```

Puis ouvrir http://127.0.0.1:8000.

## Tests et évaluation

```bash
python -m unittest discover -v
python evaluer_recherche.py
```

Le script d'évaluation lit `data/eval_recherche.json` (17 questions avec pages attendues ou refus attendu).

## Limites connues

- La page citée est parfois celle du passage le mieux classé, et non celle de la phrase exacte (par exemple, la formule des lentilles est citée p. 27 ou 28 au lieu de p. 25).
- Les réponses peuvent varier légèrement d'une exécution à l'autre.
- Le kinyarwanda n'a pas été évalué par un locuteur natif.
- L'évaluation porte sur un petit jeu de 17 questions ; les résultats ne sont pas une mesure générale.
- Résultats mesurés (8 décembre 2026, 17 questions) : 13/13 au top 4 sur les questions du manuel, 10/13 au rang 1, 4/4 de refus sur 4 questions hors manuel. La plage de Kepler a été corrigée après la première mesure (9/13 avant, 10/13 après) : voir `docs/memo.md`.