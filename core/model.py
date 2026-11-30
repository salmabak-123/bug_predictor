from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional
import joblib
import numpy as np
import pandas as pd

from core.entities import Dataset
from core.strategies import ModelStrategy, RandomForestStrategy


class ModeleML:
    """Contexte POO encapsulant le modèle ML entraîné et la stratégie choisie."""

    def __init__(
        self,
        algorithme: str = "RandomForest",
        strategy: Optional[ModelStrategy] = None,
        feature_names: Optional[List[str]] = None,
    ) -> None:
        self._algorithme: str = algorithme
        self._strategy: ModelStrategy = strategy or RandomForestStrategy()
        self._modele_entraine: Any = None
        self._feature_names: List[str] = feature_names or list(Dataset.FEATURE_COLUMNS)
        self._metriques_evaluation: Dict[str, Any] = {}

    @property
    def algorithme(self) -> str:
        return self._algorithme

    @property
    def modele_entraine(self) -> Any:
        return self._modele_entraine

    @property
    def metriques_evaluation(self) -> Dict[str, Any]:
        return self._metriques_evaluation

    def set_strategy(self, strategy: ModelStrategy) -> None:
        """Permet de changer dynamiquement d'algorithme (DP Stratégie)."""
        self._strategy = strategy
        self._algorithme = strategy.nom

    def entrainer(self, X_train: pd.DataFrame, y_train: pd.Series) -> None:
        """Entraîne le modèle sur les données fournies."""
        self._feature_names = list(X_train.columns)
        self._modele_entraine = self._strategy.fit(X_train, y_train)

    def predire(self, features: List[float] | Dict[str, float] | pd.DataFrame) -> float:
        """Retourne la probabilité de bug (classe 1) pour un vecteur de caractéristiques."""
        if self._modele_entraine is None:
            raise RuntimeError("Le modèle n'est pas encore entraîné ou chargé.")

        if isinstance(features, dict):
            row = [[float(features.get(col, 0.0)) for col in self._feature_names]]
            df = pd.DataFrame(row, columns=self._feature_names)
        elif isinstance(features, pd.DataFrame):
            df = features[self._feature_names]
        else:
            arr = np.asarray(features, dtype=float).reshape(1, -1)
            df = pd.DataFrame(arr, columns=self._feature_names)

        proba = self._modele_entraine.predict_proba(df)[0][1]
        return float(proba)

    def sauvegarder(self, chemin_modele: str) -> None:
        """Sérialise le modèle, les noms de features et les métriques sur disque."""
        path = Path(chemin_modele)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "algorithme": self._algorithme,
            "modele_entraine": self._modele_entraine,
            "feature_names": self._feature_names,
            "metriques_evaluation": self._metriques_evaluation,
        }
        joblib.dump(payload, path)

    def charger_modele(self, chemin_modele: str) -> None:
        """Charge un modèle précédemment sauvegardé."""
        path = Path(chemin_modele)
        if not path.exists():
            raise FileNotFoundError(f"Fichier modèle introuvable : {chemin_modele}")
        payload = joblib.load(path)
        self._algorithme = payload["algorithme"]
        self._modele_entraine = payload["modele_entraine"]
        self._feature_names = payload.get("feature_names", list(Dataset.FEATURE_COLUMNS))
        self._metriques_evaluation = payload.get("metriques_evaluation", {})
