from __future__ import annotations

import json
import shutil
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from core import config
from core.entities import CodeSource, Dataset
from core.singleton import ModelRegistrySingleton
from core.static_rules import diagnostiquer_bug
from pipeline.predictor import AnalyseurCode
from pipeline.trainer import EntraineurML

MAX_CODE_SIZE = 1_000_000
MAX_CSV_SIZE = 10 * 1024 * 1024

app = FastAPI(
    title="Bug Predictor API",
    description="API haute performance de prédiction et diagnostic de bugs Python",
    version="1.1.0",
)

BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


class SnippetRequest(BaseModel):
    nom_fichier: str = Field(default="snippet.py", description="Nom indicatif du fichier")
    contenu: str = Field(
        ..., min_length=1, max_length=MAX_CODE_SIZE, description="Code source Python à analyser"
    )


class GitRepoRequest(BaseModel):
    chemin_depot: str = Field(
        ...,
        min_length=1,
        description="Chemin local vers un dépôt Git (ex: .) ou URL HTTPS publique",
    )


@lru_cache(maxsize=1)
def get_analyseur() -> AnalyseurCode:
    modele = ModelRegistrySingleton().get_model()
    return AnalyseurCode(modele=modele)


@lru_cache(maxsize=4)
def _load_evaluation_comparison(mtime: float) -> Dict[str, Any]:
    report_path = config.report_path()
    if not report_path.exists():
        return {}
    return json.loads(report_path.read_text(encoding="utf-8")).get("comparison", {})


def _enrichir_prediction(code: str, resultat: Dict[str, Any]) -> Dict[str, Any]:
    return {
        **resultat,
        **diagnostiquer_bug(code, resultat),
    }


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    modele = ModelRegistrySingleton().get_model()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "algorithme": modele.algorithme,
            "metriques": modele.metriques_evaluation,
        },
    )


@app.get("/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/metrics")
async def get_metrics() -> Dict[str, Any]:
    modele = ModelRegistrySingleton().get_model()
    report_path = config.report_path()
    mtime = report_path.stat().st_mtime if report_path.exists() else 0.0
    return {
        "algorithme_actif": modele.algorithme,
        "metriques_evaluation": modele.metriques_evaluation,
        "comparaison_modeles": _load_evaluation_comparison(mtime),
    }


def _executer_prediction_sync(nom_fichier: str, contenu: str) -> Dict[str, Any]:
    analyseur = get_analyseur()
    code_obj = CodeSource(nom_fichier=nom_fichier, contenu=contenu)
    prediction = analyseur.analyser(code_obj)
    return _enrichir_prediction(contenu, prediction.retourner_resultat())


@app.post("/predict/snippet")
async def recevoir_code(payload: SnippetRequest) -> Dict[str, Any]:
    try:
        return await run_in_threadpool(_executer_prediction_sync, payload.nom_fichier, payload.contenu)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _decoder_source(raw_bytes: bytes) -> str:
    """Décode un fichier source en acceptant UTF-8 (avec ou sans BOM) et UTF-16."""
    if raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw_bytes.decode("utf-16", errors="ignore")
    return raw_bytes.decode("utf-8-sig", errors="ignore")


@app.post("/predict/file")
async def recevoir_fichier(file: UploadFile = File(...)) -> Dict[str, Any]:
    if not file.filename or not file.filename.endswith(".py"):
        raise HTTPException(
            status_code=400, detail="Veuillez importer un fichier Python (.py) valide."
        )

    raw_bytes = await file.read(MAX_CODE_SIZE + 1)
    if len(raw_bytes) > MAX_CODE_SIZE:
        raise HTTPException(status_code=413, detail="Fichier trop volumineux (max 1 Mo).")
    contenu = _decoder_source(raw_bytes)
    try:
        return await run_in_threadpool(_executer_prediction_sync, file.filename, contenu)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _executer_git_sync(chemin_depot: str) -> Dict[str, Any]:
    analyseur = get_analyseur()
    rapport = analyseur.analyser_depot_git(chemin_depot)
    contenus = rapport.pop("contenus", {})
    return {
        **rapport,
        "predictions": [
            _enrichir_prediction(contenus.get(item["nom_fichier"], ""), item)
            for item in rapport["predictions"]
        ],
    }


@app.post("/predict/git")
async def recevoir_depot_git(payload: GitRepoRequest) -> Dict[str, Any]:
    try:
        return await run_in_threadpool(_executer_git_sync, payload.chemin_depot)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _entrainer_sync(csv_path: str) -> Dict[str, Any]:
    dataset = Dataset(csv_path)
    dataset.importer()
    dataset.nettoyer()

    entraineur = EntraineurML()
    comparatif = entraineur.comparer_algorithmes(dataset)
    modele = ModelRegistrySingleton().reload_model(str(config.model_path()))
    get_analyseur.cache_clear()
    _load_evaluation_comparison.cache_clear()
    return {
        "message": "Entraînement et évaluation terminés avec succès.",
        "algorithme_actif": modele.algorithme,
        "metriques_evaluation": modele.metriques_evaluation,
        "comparaison_modeles": comparatif,
    }


@app.post("/train/dataset")
async def entrainer_depuis_dataset(file: UploadFile = File(...)) -> Dict[str, Any]:
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(
            status_code=400, detail="Veuillez fournir un dataset au format CSV (.csv)."
        )

    if file.size is not None and file.size > MAX_CSV_SIZE:
        raise HTTPException(status_code=413, detail="Dataset trop volumineux (max 10 Mo).")

    tmp_dir = tempfile.mkdtemp(prefix="bug_predictor_ds_")
    try:
        # Nom fixe : le nom fourni par le client ne doit pas servir de chemin.
        csv_path = Path(tmp_dir) / "dataset.csv"
        with csv_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        return await run_in_threadpool(_entrainer_sync, str(csv_path))
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
