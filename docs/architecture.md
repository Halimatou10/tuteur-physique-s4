# Architecture

```mermaid
flowchart LR
    A[Manuel REB PDF] --> B[Extraction et découpage<br/>tuteur/manuel.py]
    B --> C[Passages avec unité, section, page imprimée]
    C --> D[Index d'embeddings<br/>data/index/ Chroma]
    Q[Question de l'élève] --> R[Réécriture LLM<br/>tuteur/moteur.py]
    R --> S[Recherche top 4 + seuil de refus]
    D --> S
    S -->|score sous le seuil| N[Je ne sais pas]
    S -->|passages retenus| L[Réponse LLM via OpenRouter<br/>uniquement à partir des passages]
    L --> W[Interface web FastAPI<br/>app.py + templates/index.html]
    N --> W
```