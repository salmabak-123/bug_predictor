import time

from core import config
from core.entities import Dataset
from pipeline.trainer import EntraineurML


def test_best_model_beats_majority_baseline(tmp_path):
    dataset = Dataset(str(config.DEFAULT_DATASET))
    dataset.importer()
    dataset.nettoyer()
    results = EntraineurML().comparer_algorithmes(dataset, output_dir=str(tmp_path))
    baseline = results.pop("baseline")
    best = max(results.values(), key=lambda r: r["cv_balanced_accuracy"])

    assert best["balanced_accuracy"] > baseline["balanced_accuracy"] + 0.10
    assert best["roc_auc"] > 0.70


def test_snippet_prediction_latency(api_client, sample_clean_code):
    api_client.post("/predict/snippet", json={"contenu": sample_clean_code})  # chargement
    start = time.perf_counter()
    response = api_client.post("/predict/snippet", json={"contenu": sample_clean_code})
    assert response.status_code == 200
    assert (time.perf_counter() - start) * 1000 < 500.0
