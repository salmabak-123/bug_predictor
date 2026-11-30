from __future__ import annotations

from abc import ABC, abstractmethod
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


class ModelStrategy(ABC):
    """Interface Strategy permettant d'interchanger les algorithmes de ML."""

    @property
    @abstractmethod
    def nom(self) -> str:
        """Nom lisible de l'algorithme."""

    @abstractmethod
    def build_estimator(self) -> Pipeline:
        """Construit le pipeline scikit-learn associé à l'algorithme."""

    def fit(self, X_train: np.ndarray, y_train: np.ndarray) -> Pipeline:
        estimator = self.build_estimator()
        estimator.fit(X_train, y_train)
        return estimator


class RandomForestStrategy(ModelStrategy):
    """Stratégie par défaut : Random Forest (alignée sur les diagrammes UML)."""

    def __init__(self, n_estimators: int = 150, max_depth: int = 10, random_state: int = 42) -> None:
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.random_state = random_state

    @property
    def nom(self) -> str:
        return "RandomForest"

    def build_estimator(self) -> Pipeline:
        return Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                (
                    "classifier",
                    RandomForestClassifier(
                        n_estimators=self.n_estimators,
                        max_depth=self.max_depth,
                        class_weight="balanced",
                        random_state=self.random_state,
                    ),
                ),
            ]
        )


class LogisticRegressionStrategy(ModelStrategy):
    """Stratégie linéaire de référence (baseline explicable)."""

    def __init__(self, C: float = 1.0, random_state: int = 42) -> None:
        self.C = C
        self.random_state = random_state

    @property
    def nom(self) -> str:
        return "LogisticRegression"

    def build_estimator(self) -> Pipeline:
        return Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                (
                    "classifier",
                    LogisticRegression(
                        C=self.C,
                        class_weight="balanced",
                        max_iter=1000,
                        random_state=self.random_state,
                    ),
                ),
            ]
        )


class GradientBoostingStrategy(ModelStrategy):
    """Stratégie de boosting sur arbres de décision."""

    def __init__(
        self, n_estimators: int = 120, learning_rate: float = 0.08, random_state: int = 42
    ) -> None:
        self.n_estimators = n_estimators
        self.learning_rate = learning_rate
        self.random_state = random_state

    @property
    def nom(self) -> str:
        return "GradientBoosting"

    def build_estimator(self) -> Pipeline:
        return Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                (
                    "classifier",
                    GradientBoostingClassifier(
                        n_estimators=self.n_estimators,
                        learning_rate=self.learning_rate,
                        random_state=self.random_state,
                    ),
                ),
            ]
        )
