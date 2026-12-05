"""Tests d'acceptation : un test par exigence de l'énoncé du mini-projet."""
import subprocess

from core import config


def test_user_can_import_dataset_train_and_see_evaluation(api_client):
    """Import dataset, prétraitement, entraînement et évaluation."""
    with open(config.DEFAULT_DATASET, "rb") as f:
        response = api_client.post("/train/dataset", files={"file": ("d.csv", f, "text/csv")})

    assert response.status_code == 200
    metrics = response.json()["metriques_evaluation"]
    for name in ("accuracy", "balanced_accuracy", "precision", "recall", "f1_score", "roc_auc"):
        assert 0.0 <= metrics[name] <= 1.0


def test_user_can_analyse_pasted_code(api_client, sample_complex_code):
    body = api_client.post("/predict/snippet", json={"contenu": sample_complex_code}).json()
    assert body["niveau_risque"] in {"Faible", "Moyen", "Élevé"}
    assert body["type_bug"]


def test_user_can_analyse_uploaded_file(api_client, sample_py_file):
    with open(sample_py_file, "rb") as f:
        response = api_client.post("/predict/file", files={"file": ("m.py", f)})
    assert response.status_code == 200
    assert response.json()["nom_fichier"] == "m.py"


def test_user_gets_git_files_ranked_by_risk(api_client, tmp_path, sample_complex_code):
    (tmp_path / "simple.py").write_text("X = 1\n", encoding="utf-8")
    (tmp_path / "complex.py").write_text(sample_complex_code, encoding="utf-8")
    for command in (
        ["init"],
        ["add", "."],
        ["-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-m", "init"],
    ):
        subprocess.run(["git", *command], cwd=tmp_path, check=True, capture_output=True)

    body = api_client.post("/predict/git", json={"chemin_depot": str(tmp_path)}).json()

    scores = [p["probabilite_bug"] for p in body["predictions"]]
    assert body["total_analyses"] == 2
    assert scores == sorted(scores, reverse=True)
