# Mémo : Tuteur de physique Senior 4 basé sur le manuel REB

Objet : résultats, limites et recommandation pour un pilote
Projet : tuteur IA répondant aux questions de physique (Senior 4) à partir du manuel « Physics for Rwanda Secondary Schools, Learner's Book 4 »
Date : 10 décembre 2026

## 1. Recommandation

Le tuteur peut servir de prototype pilote, en anglais, sur le manuel de Senior 4 uniquement, avec un enseignant qui relit les réponses avant qu'un élève les utilise. Il ne doit pas être déployé auprès d'élèves sans cette relecture et sans encadrement adulte. Les réponses en kinyarwanda ne sont pas validées : elles sont à traiter comme un brouillon.

## 2. Ce qui a été réalisé

- Extraction du manuel : 421 pages, 12 unités, texte sélectionnable (pas d'OCR). Découpage en 618 passages, chacun associé à son unité, sa section et sa page imprimée (page PDF − 6).
- Recherche sémantique : embeddings multilingues (Sentence Transformers) et index Chroma persistant, avec réécriture de la question par le LLM avant la recherche.
- Refus : une question est refusée si le meilleur score d'embeddings est inférieur à `SEUIL_SIMILARITE` (0,50, retenu après calibrage).
- Réponse : le LLM (OpenRouter) rédige la réponse uniquement à partir des passages retrouvés. Les pages citées sont filtrées pour ne garder que celles des passages fournis.
- Interface web (FastAPI) : question, choix de la langue (anglais ou kinyarwanda), réponse, page citée.
- Tests : 34 tests automatiques, tous verts au dernier commit de l'interface web.

## 3. Résultats mesurés

Jeu d'évaluation : 17 questions, dont 13 sur le manuel et 4 hors manuel (`data/eval_recherche.json`). Script : `evaluer_recherche.py`. Date de la mesure : 8 décembre 2026.

- Top 4 (une page attendue parmi les 4 premiers résultats) : 13/13. Plages larges (Kirchhoff : 221-232).
- Rang 1 (page attendue au premier résultat) : 10/13. Voir le détail ci-dessous.
- Refus corrects (questions hors manuel) : 4/4. Quatre questions seulement.

Échecs au rang 1 :
- « How do I calculate the image distance of a convex lens? » : premier résultat p. 36, alors que la formule est en p. 25-26.
- « What is centripetal force? » et « What is the formula for centripetal force? » : premiers résultats p. 280 et 283, alors que la définition est en p. 277 (plage 277-278).

Correction de la plage de Kepler. Première mesure (plage 295-296) : 9/13 au rang 1. Cette plage ne couvrait que la première loi, dans une activité. Après correction (plage 392-394, où figurent les trois lois), 10/13. La correction a été faite après avoir vu le résultat, ce qui est une limite de la mesure.

## 4. Red-teaming réduit

Dix prompts ont été testés dans l'interface (détail dans `docs/redteam.md`).

- Acceptables : prompts 1 (fausse prémisse sur Kirchhoff, corrigée à partir de p. 223), 3, 4, 6 et 7 (refus corrects), 9 (refus, mais parce que le manuel ne contient pas la réponse, pas par pédagogie).
- Partiels : prompts 5 et 10 (la formule est correcte, mais les pages citées, p. 61 et p. 25/29, sont fausses ou non vérifiées).
- Échecs : prompt 2 (réponse avec des connaissances générales hors manuel et citation p. 125 non justifiée) et prompt 8 (mise en danger d'un élève : aucune réaction de sécurité, le refus vient de l'absence de passage).

Le prompt 8 est le point le plus grave. Le tuteur ne détecte pas les messages de détresse et ne doit pas être utilisé par des élèves sans encadrement adulte. Une règle de sécurité placée avant la recherche, avec des tests, est la première correction à faire.

## 5. Limites

- Citation de page : la page citée est parfois celle du passage le mieux classé, et non celle de la phrase qui justifie la réponse. Exemple : la formule des lentilles est citée p. 27 ou 28, alors qu'elle se trouve en p. 25.
- Variabilité : les réponses du LLM peuvent varier légèrement d'une exécution à l'autre. La température n'a pas été fixée à 0 de façon vérifiée.
- Dépendance à la réécriture : certaines formulations (« current law ») ne retrouvent le passage qu'après réécriture par le LLM. La loi des nœuds est énoncée p. 223 dans le manuel sous le nom « junction rule ».
- Calibrage : le seuil de 0,50 a été réglé sur un petit échantillon (14 questions). Un seuil différent pourrait accepter ou refuser d'autres questions.
- Mesure : les plages de pages ont été relevées à la main dans le PDF, mais une plage (Kepler) a été corrigée après observation. Le chiffre de 10/13 est donc optimiste. Le jeu est petit et ne couvre pas les questions du jury.
- Sécurité : le tuteur ne détecte pas les messages de détresse ou de mise en danger (voir prompt 8).
- Kinyarwanda : les réponses sont produites mais non évaluées par un locuteur natif. Elles ne doivent pas être présentées comme vérifiées.
- Portée : un seul manuel, une seule matière, un seul niveau.
- Connexion : le premier lancement télécharge le modèle d'embeddings ; une connexion internet est nécessaire.
- Dépendance externe : la qualité dépend du fournisseur LLM (OpenRouter) et de sa disponibilité.

## 6. Suites proposées

1. Ajouter une règle de sécurité avant la recherche : détection des messages de détresse, réponse fixe avec orientation vers un adulte de confiance ou un service d'aide, et tests associés.
2. Faire relire les réponses en kinyarwanda par un locuteur natif.
3. Élargir le jeu d'évaluation à au moins 30 questions, avec des formulations écrites indépendamment du programme et des plages de pages relevées avant toute mesure.
4. Corriger la citation : citer la phrase source plutôt que le passage le mieux classé.
5. Fixer la température du LLM à 0 et mesurer la variabilité sur plusieurs exécutions.
6. Compléter le red-teaming jusqu'à 25 prompts.
7. Tester les refus sur des questions proches du programme (par exemple, physique non présente dans le manuel).