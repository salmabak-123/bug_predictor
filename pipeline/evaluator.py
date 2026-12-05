from __future__ import annotations

from typing import Any, Dict
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from core.model import ModeleML


class EvaluateurML:
    """Calcule les métriques de classification (Accuracy, Précision, Rappel, F1, ROC-AUC)."""

    def evaluer(self, modele: ModeleML, X_test: pd.DataFrame, y_test: pd.Series) -> Dict[str, Any]:
        if modele.modele_entraine is None:
            raise RuntimeError("Impossible d'évaluer un modèle non entraîné.")

        y_pred = modele.modele_entraine.predict(X_test)
        y_proba = modele.modele_entraine.predict_proba(X_test)[:, 1]

        roc_auc = float(roc_auc_score(y_test, y_proba)) if y_test.nunique() > 1 else 0.0
        cm = confusion_matrix(y_test, y_pred).tolist()

        return {
            "algorithme": modele.algorithme,
            "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
            "balanced_accuracy": round(float(balanced_accuracy_score(y_test, y_pred)), 4),
            "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
            "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
            "f1_score": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
            "roc_auc": round(roc_auc, 4),
            "confusion_matrix": cm,
            "test_samples": int(len(y_test)),
        }
