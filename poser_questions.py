from main import charger_env, chemin_du_manuel
from tuteur.manuel import extraire_passages
from tuteur.moteur import initialiser_index, repondre

charger_env()
passages = extraire_passages(chemin_du_manuel())
print("Nombre de passages :", len(passages))
initialiser_index(passages)

questions = [
    # Dans le manuel, formulées autrement
    "What is the thin lens formula?",
    "State Kirchhoff's current law.",
    "What is centripetal force?",
    "Who is the president of France?",
    
    # Hors du manuel
    "How does photosynthesis work?",
    "Who is the president of France?",
    "Explain quantum entanglement.",
    "What is the capital of Rwanda?",
]

for q in questions:
    print("\n" + "=" * 60)
    print("QUESTION :", q)
    print(repondre(q))