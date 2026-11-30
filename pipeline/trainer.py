from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict

from core.entities import Dataset
from core.model import ModeleML
from core.strategies import (
    GradientBoostingStrategy,
    LogisticRegressionStrategy,
    ModelStrategy,
    RandomForestStrategy,
)
from pipeline.evaluator import EvaluateurML
from utils.sample_generator import ensure_default_dataset


class EntraineurML:
    """Orchestre l'entraînement, la comparaison et la sauvegarde des modèles ML."""

    STRATEGIES: Dict[str, ModelStrategy] = {
        "random_forest": RandomForestStrategy(),
        "logistic_regression": LogisticRegressionStrategy(),
        "gradient_boosting": GradientBoostingStrategy(),
    }

    def __init__(self, strategy: ModelStrategy | None = None) -> None:
        self._strategy = strategy or RandomForestStrategy()
        self._evaluateur = EvaluateurML()

    def entrainer(self, dataset: Dataset) -> tuple[ModeleML, Dict[str, Any]]:
        X_train, X_test, y_train, y_test = dataset.diviser()
        modele = ModeleML(algorithme=self._strategy.nom, strategy=self._strategy)
        modele.entrainer(X_train, y_train)
        metrics = self.evaluer(modele, X_test, y_test)
        modele._metriques_evaluation = metrics
        return modele, metrics

    def evaluer(self, modele: ModeleML, X_test, y_test) -> Dict[str, Any]:
        return self._evaluateur.evaluer(modele, X_test, y_test)

    def sauvegarder(self, modele: ModeleML, chemin_modele: str) -> None:
        modele.sauvegarder(chemin_modele)

    def comparer_algorithmes(
        self, dataset: Dataset, output_dir: str = "models"
    ) -> Dict[str, Any]:
        """Entraîne toutes les stratégies disponibles, compare leur F1-score et sauvegarde le meilleur."""
        X_train, X_test, y_train, y_test = dataset.diviser()
        comparatif: Dict[str, Any] = {}
        meilleur_modele: ModeleML | None = None
        meilleur_f1 = -1.0

        for key, strat in self.STRATEGIES.items():
            modele = ModeleML(algorithme=strat.nom, strategy=strat)
            modele.entrainer(X_train, y_train)
            metrics = self.evaluer(modele, X_test, y_test)
            modele._metriques_evaluation = metrics
            comparatif[key] = metrics

            if metrics["f1_score"] > meilleur_f1:
                meilleur_f1 = metrics["f1_score"]
                meilleur_modele = modele

        if meilleur_modele is not None:
            model_path = str(Path(output_dir) / "bug_predictor_rf.joblib")
            self.sauvegarder(meilleur_modele, model_path)
            metrics_path = Path(output_dir) / "evaluation_report.json"
            metrics_path.write_text(
                json.dumps(
                    {
                        "best_model": meilleur_modele.algorithme,
                        "comparison": comparatif,
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        return comparatif


def main() -> None:
    parser = argparse.ArgumentParser(description="Entraînement du modèle Bug Predictor")
    parser.add_argument(
        "--dataset",
        default="data/processed/bug_metrics_sample.csv",
        help="Chemin vers le dataset CSV",
    )
    parser.add_argument(
        "--output-dir",
        default="models",
        help="Dossier de sauvegarde du modèle et du rapport d'évaluation",
    )
    args = parser.parse_args()

    csv_path = ensure_default_dataset(args.dataset)
    dataset = Dataset(csv_path)
    dataset.importer()
    dataset.nettoyer()

    entraineur = EntraineurML()
    comparatif = entraineur.comparer_algorithmes(dataset, output_dir=args.output_dir)
    print(json.dumps(comparatif, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
