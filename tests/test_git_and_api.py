import subprocess
from fastapi.testclient import TestClient
from app.api import app
from utils.git_analyzer import AnalyseurGit
from utils.sample_generator import generate_synthetic_defect_dataset


def _init_git_repo(repo_dir):
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Hajar"], cwd=repo_dir, check=True)
    subprocess.run(["git", "config", "user.email", "hajar@uca.ac.ma"], cwd=repo_dir, check=True)

    f1 = repo_dir / "service.py"
    f1.write_text("def compute(x):\n    if x > 0:\n        return x * 2\n    return 0\n", encoding="utf-8")
    subprocess.run(["git", "add", "service.py"], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "feat: initial service"], cwd=repo_dir, check=True, capture_output=True)

    f1.write_text("def compute(x):\n    if x >= 0:\n        return x * 2\n    return 0\n", encoding="utf-8")
    subprocess.run(["git", "add", "service.py"], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-m", "fix: handle zero bug"], cwd=repo_dir, check=True, capture_output=True)


def test_analyseur_git_history_and_files(tmp_path):
    _init_git_repo(tmp_path)
    analyseur = AnalyseurGit(str(tmp_path))
    hist = analyseur.extraire_historique()

    assert "service.py" in hist
    assert hist["service.py"]["commit_count"] == 2.0
    assert hist["service.py"]["bugfix_commit_count"] == 1.0
    assert hist["service.py"]["author_count"] == 1.0

    fichiers = analyseur.recuperer_fichiers()
    assert len(fichiers) == 1
    assert fichiers[0].nom_fichier == "service.py"


def test_api_endpoints_end_to_end(tmp_path):
    _init_git_repo(tmp_path)
    client = TestClient(app)

    # 1. Santé & métriques
    assert client.get("/health").status_code == 200
    r_metrics = client.get("/metrics")
    assert r_metrics.status_code == 200
    assert "algorithme_actif" in r_metrics.json()

    # 2. Prédiction sur snippet valide & invalide
    r_ok = client.post(
        "/predict/snippet",
        json={"nom_fichier": "demo.py", "contenu": "def f(a, b):\n    return a + b\n"},
    )
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert 0.0 <= body["probabilite_bug"] <= 1.0
    assert body["niveau_risque"] in {"Faible", "Moyen", "Élevé"}

    r_bad = client.post(
        "/predict/snippet",
        json={"nom_fichier": "bad.py", "contenu": "def broken(:"},
    )
    assert r_bad.status_code == 400

    # 3. Upload d'un fichier .py (valide) et d'un fichier non-.py (rejeté)
    r_file_ok = client.post(
        "/predict/file",
        files={"file": ("module.py", b"def hello():\n    return 42\n", "text/x-python")},
    )
    assert r_file_ok.status_code == 200

    r_file_bad = client.post(
        "/predict/file",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert r_file_bad.status_code == 400

    # 4. Analyse d'un dépôt Git local
    r_git = client.post("/predict/git", json={"chemin_depot": str(tmp_path)})
    assert r_git.status_code == 200
    assert r_git.json()["total_analyses"] == 1

    # 5. Ré-entraînement via upload CSV
    csv_path = generate_synthetic_defect_dataset(str(tmp_path / "mini.csv"), n_samples=120)
    with open(csv_path, "rb") as f:
        r_train = client.post("/train/dataset", files={"file": ("mini.csv", f, "text/csv")})
    assert r_train.status_code == 200
    assert "comparaison_modeles" in r_train.json()