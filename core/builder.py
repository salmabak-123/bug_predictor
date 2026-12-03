from __future__ import annotations

from typing import Dict, Optional
from core.entities import Dataset
from core.model import ModeleML
from core.strategies import ModelStrategy, RandomForestStrategy


class BugPredictorPipelineBuilder:
    """Design Pattern Builder : assemble étape par étape le système de prédiction."""

    def __init__(self) -> None:
        self._dataset: Optional[Dataset] = None
        self._strategy: ModelStrategy = RandomForestStrategy()
        self._modele: Optional[ModeleML] = None
        self._metrics: Dict[str, object] = {}

    def with_dataset(self, csv_path: str) -> "BugPredictorPipelineBuilder":
        self._dataset = Dataset(csv_path)
        self._dataset.importer()
        self._dataset.nettoyer()
        return self

    def with_strategy(self, strategy: ModelStrategy) -> "BugPredictorPipelineBuilder":
        self._strategy = strategy
        return self

    def build_and_train(self, test_size: float = 0.2, random_state: int = 42) -> "BugPredictorPipelineBuilder":
        from pipeline.evaluator import EvaluateurML

        if self._dataset is None:
            raise ValueError("Le dataset doit être configuré avant l'entraînement.")

        X_train, X_test, y_train, y_test = self._dataset.diviser(
            test_size=test_size, random_state=random_state
        )
        modele = ModeleML(algorithme=self._strategy.nom, strategy=self._strategy)
        modele.entrainer(X_train, y_train)

        evaluateur = EvaluateurML()
        self._metrics = evaluateur.evaluer(modele, X_test, y_test)
        modele._metriques_evaluation = self._metrics
        self._modele = modele
        return self

    def save_model(self, output_path: str) -> "BugPredictorPipelineBuilder":
        if self._modele is None:
            raise ValueError("Aucun modèle entraîné à sauvegarder.")
        self._modele.sauvegarder(output_path)
        return self

    def get_result(self) -> ModeleML:
        if self._modele is None:
            raise ValueError("Le modèle n'a pas encore été construit.")
        return self._modele


class PipelineDirector:
    """Ordonnance les étapes standard du Builder."""

    def __init__(self, builder: BugPredictorPipelineBuilder) -> None:
        self._builder = builder

    def construct_default_model(
        self, csv_path: str, output_path: str, strategy: Optional[ModelStrategy] = None
    ) -> ModeleML:
        chosen_strategy = strategy or RandomForestStrategy()
        return (
            self._builder.with_dataset(csv_path)
            .with_strategy(chosen_strategy)
            .build_and_train()
            .save_model(output_path)
            .get_result()
        )
