"""Chemins du projet (surchargeables par variable d'environnement)."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATASET = ROOT / "data" / "processed" / "defectors_time_sample.csv"


def model_dir() -> Path:
    return Path(os.environ.get("BUG_PREDICTOR_MODEL_DIR", ROOT / "models"))


def model_path() -> Path:
    return model_dir() / "bug_predictor.joblib"


def report_path() -> Path:
    return model_dir() / "evaluation_report.json"
