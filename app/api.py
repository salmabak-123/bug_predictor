from __future__ import annotations

import ast
import json
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from core.entities import CodeSource, Dataset
from core.singleton import ModelRegistrySingleton
from pipeline.predictor import AnalyseurCode
from pipeline.trainer import EntraineurML


app = FastAPI(
    title="Bug Predictor API",
    description="API de prédiction automatique des fichiers logiciels à risque de bugs",
    version="1.0.0",
)

BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


class SnippetRequest(BaseModel):
    nom_fichier: str = Field(default="snippet.py", description="Nom indicatif du fichier")
    contenu: str = Field(..., min_length=1, description="Code source Python à analyser")


class GitRepoRequest(BaseModel):
    chemin_depot: str = Field(
        ...,
        min_length=1,
        description="Chemin local vers un dépôt Git (ex: .) ou URL HTTPS publique",
    )


def get_analyseur() -> AnalyseurCode:
    modele = ModelRegistrySingleton().get_model()
    return AnalyseurCode(modele=modele)


def _has_loop_exit(node: ast.AST) -> bool:
    """Vérifie si une boucle contient une sortie explicite non imbriquée dans une autre boucle."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.Break, ast.Return, ast.Raise)):
            return True
        if isinstance(child, ast.Expr) and isinstance(child.value, ast.Call):
            func = child.value.func
            if isinstance(func, ast.Attribute) and func.attr in {"exit", "_exit"}:
                return True
            if isinstance(func, ast.Name) and func.id == "exit":
                return True
        if not isinstance(child, (ast.For, ast.While, ast.AsyncFor)):
            if _has_loop_exit(child):
                return True
    return False


def _is_always_true_test(test: ast.AST) -> bool:
    return isinstance(test, ast.Constant) and test.value is True


def _is_simple_guard_if(node: ast.AST) -> bool:
    """Retourne True si un bloc If sert uniquement de garde de sortie simple."""
    if not isinstance(node, ast.If) or node.orelse:
        return False
    stmts = node.body
    return len(stmts) == 1 and isinstance(stmts[0], (ast.Break, ast.Return, ast.Raise))


def _has_deep_nesting(node: ast.AST, depth: int = 0) -> bool:
    """Détecte une imbrication profonde (au moins 2 niveaux de contrôle non triviaux)."""
    branch_types = (ast.If, ast.For, ast.While, ast.AsyncFor, ast.With)
    if _is_simple_guard_if(node):
        return any(_has_deep_nesting(child, depth) for child in ast.iter_child_nodes(node))
    next_depth = depth + 1 if isinstance(node, branch_types) else depth
    if next_depth >= 2:
        return True
    return any(_has_deep_nesting(child, next_depth) for child in ast.iter_child_nodes(node))


def diagnostiquer_bug(code: str, resultat: Dict[str, Any]) -> Dict[str, str]:
    """Identifie le type de bug potentiel et la cause probable à partir du code."""
    prob = float(resultat.get("probabilite_bug", 0.0) or 0.0)

    try:
        tree = ast.parse(code)
    except SyntaxError:
        return {
            "type_bug": "Erreur de syntaxe",
            "detail_bug": "Le code Python contient une erreur de syntaxe qui empêchera son exécution.",
        }

    for node in ast.walk(tree):
        if isinstance(node, ast.While) and not _has_loop_exit(node):
            if _is_always_true_test(node.test):
                return {
                    "type_bug": "Boucle infinie (non terminante)",
                    "detail_bug": "La boucle while True ne contient aucun break, return, raise ou exit pour s'arrêter.",
                }
            return {
                "type_bug": "Boucle potentiellement infinie",
                "detail_bug": "La condition de la boucle while n'a pas de sortie explicite garantie dans son corps.",
            }

    has_try_except = any(isinstance(node, ast.Try) for node in ast.walk(tree))
    risky_calls = {"open", "eval", "exec", "input"}
    risky_attrs = {"get", "post", "request", "connect", "execute", "read", "write"}

    has_io_or_exec = any(
        isinstance(node, ast.Call)
        and (
            (isinstance(node.func, ast.Name) and node.func.id in risky_calls)
            or (isinstance(node.func, ast.Attribute) and node.func.attr in risky_attrs)
        )
        for node in ast.walk(tree)
    )

    max_func_len = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            longueur = (node.end_lineno or node.lineno) - node.lineno + 1
            max_func_len = max(max_func_len, longueur)

    if has_io_or_exec and not has_try_except:
        return {
            "type_bug": "Gestion d'exceptions manquante (I/O ou exécution)",
            "detail_bug": "Appel d'entrée/sortie ou d'exécution sans bloc try/except pour gérer les erreurs ou exceptions.",
        }
    if max_func_len > 40:
        return {
            "type_bug": "Fonction trop longue / Couplage élevé",
            "detail_bug": f"Une fonction atteint {max_func_len} lignes, augmentant le risque d'états incohérents et d'effets de bord.",
        }
    if _has_deep_nesting(tree):
        return {
            "type_bug": "Complexité conditionnelle / Boucles imbriquées",
            "detail_bug": "Plusieurs niveaux de conditions ou boucles imbriquées augmentent les cas limites et les erreurs de logique.",
        }

    return {
        "type_bug": "Aucun bug détecté",
        "detail_bug": f"La boucle ou le bloc se termine correctement et aucune anomalie critique n'a été détectée (probabilité ML : {prob * 100:.1f}%).",
    }


def _enrichir_prediction(code: str, resultat: Dict[str, Any]) -> Dict[str, Any]:
    diagnostic = diagnostiquer_bug(code, resultat)
    return {
        **resultat,
        **diagnostic,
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
    report_path = Path("models/evaluation_report.json")
    comparison = {}
    if report_path.exists():
        comparison = json.loads(report_path.read_text(encoding="utf-8")).get("comparison", {})
    return {
        "algorithme_actif": modele.algorithme,
        "metriques_evaluation": modele.metriques_evaluation,
        "comparaison_modeles": comparison,
    }


@app.post("/predict/snippet")
async def recevoir_code(payload: SnippetRequest) -> Dict[str, Any]:
    analyseur = get_analyseur()
    code_obj = CodeSource(nom_fichier=payload.nom_fichier, contenu=payload.contenu)
    try:
        prediction = analyseur.analyser(code_obj)
        return _enrichir_prediction(payload.contenu, prediction.retourner_resultat())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/predict/file")
async def recevoir_fichier(file: UploadFile = File(...)) -> Dict[str, Any]:
    if not file.filename or not file.filename.endswith(".py"):
        raise HTTPException(
            status_code=400, detail="Veuillez importer un fichier Python (.py) valide."
        )

    raw_bytes = await file.read()
    contenu = raw_bytes.decode("utf-8", errors="ignore")
    analyseur = get_analyseur()
    code_obj = CodeSource(nom_fichier=file.filename, contenu=contenu)
    try:
        prediction = analyseur.analyser(code_obj)
        return _enrichir_prediction(contenu, prediction.retourner_resultat())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/predict/git")
async def recevoir_depot_git(payload: GitRepoRequest) -> Dict[str, Any]:
    analyseur = get_analyseur()
    try:
        rapport = analyseur.analyser_depot_git(payload.chemin_depot)
        repo_path = Path(payload.chemin_depot)
        predictions_enrichies = []
        for item in rapport.get("predictions", []):
            fichier_rel = item.get("fichier") or item.get("nom_fichier") or ""
            source_file = repo_path / fichier_rel if fichier_rel else None
            contenu = (
                source_file.read_text(encoding="utf-8", errors="ignore")
                if source_file and source_file.is_file()
                else ""
            )
            predictions_enrichies.append(_enrichir_prediction(contenu, item))
        return {
            **rapport,
            "predictions": predictions_enrichies,
        }
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/train/dataset")
async def entrainer_depuis_dataset(file: UploadFile = File(...)) -> Dict[str, Any]:
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(
            status_code=400, detail="Veuillez fournir un dataset au format CSV (.csv)."
        )

    tmp_dir = tempfile.mkdtemp(prefix="bug_predictor_ds_")
    try:
        csv_path = Path(tmp_dir) / file.filename
        with csv_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        dataset = Dataset(str(csv_path))
        dataset.importer()
        dataset.nettoyer()

        entraineur = EntraineurML()
        comparatif = entraineur.comparer_algorithmes(dataset, output_dir="models")
        modele = ModelRegistrySingleton().reload_model("models/bug_predictor_rf.joblib")
        return {
            "message": "Entraînement et évaluation terminés avec succès.",
            "algorithme_actif": modele.algorithme,
            "metriques_evaluation": modele.metriques_evaluation,
            "comparaison_modeles": comparatif,
        }
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)