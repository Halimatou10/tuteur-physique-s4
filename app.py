"""API FastAPI du tuteur de physique."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from main import charger_env, chemin_du_manuel
from tuteur.manuel import extraire_passages
from tuteur.moteur import initialiser_index, repondre

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "templates"))
_index_initialise = False


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Charge les paramètres et initialise l'index une seule fois au démarrage."""
    global _index_initialise
    if not _index_initialise:
        charger_env()
        os.environ["TUTEUR_DEBUG"] = "0"
        passages = extraire_passages(chemin_du_manuel())
        initialiser_index(passages)
        _index_initialise = True
    yield


app = FastAPI(title="Tuteur de physique S4", lifespan=lifespan)


class QuestionRequest(BaseModel):
    """Corps JSON de la requête de réponse."""

    question: str
    langue: Literal["en", "rw"] = "en"


@app.get("/", response_class=HTMLResponse)
def accueil(request: Request) -> HTMLResponse:
    """Affiche l'interface web du tuteur."""
    return TEMPLATES.TemplateResponse(request, "index.html")


@app.post("/question")
def question(request: QuestionRequest) -> dict[str, str]:
    """Répond à une question, ou renvoie des erreurs API sans détails internes."""
    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="La question ne peut pas être vide.",
        )

    try:
        reponse = repondre(request.question, langue=request.langue)
    except Exception as erreur:
        raise HTTPException(
            status_code=503,
            detail="Le service de réponse est indisponible, réessaie plus tard",
        ) from erreur

    return {"reponse": reponse, "langue": request.langue}
