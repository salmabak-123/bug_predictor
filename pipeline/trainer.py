from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict

from sklearn.dummy import DummyClassifier
from sklearn.model_selection import cross_val_score

from core import config
from core.entities import Dataset
from core.model import ModeleML
from core.strategies import (
    GradientBoostingStrategy,
    LogisticRegressionStrategy,
    ModelStrategy,
    RandomForestStrategy,
)
from pipeline.evaluator import EvaluateurML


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
        self, dataset: Dataset, output_dir: str | None = None
    ) -> Dict[str, Any]:
        """Compare les stratégies et sauvegarde la meilleure.

        La sélection utilise la balanced accuracy en validation croisée sur le jeu
        d'entraînement ; le jeu de test sert uniquement à l'évaluation.
        """
        X_train, X_test, y_train, y_test = dataset.diviser()
        comparatif: Dict[str, Any] = {}
        meilleur_modele: ModeleML | None = None
        meilleur_score = -1.0
        if y_train.nunique() < 2 or y_train.value_counts().min() < 3:
            raise ValueError("Le dataset doit contenir assez d'exemples des deux classes.")

        for key, strat in self.STRATEGIES.items():
            modele = ModeleML(algorithme=strat.nom, strategy=strat)
            modele.entrainer(X_train, y_train)
            metrics = self.evaluer(modele, X_test, y_test)
            modele._metriques_evaluation = metrics
            score = cross_val_score(
                strat.build_estimator(), X_train, y_train, cv=3, scoring="balanced_accuracy"
            ).mean()
            metrics["cv_balanced_accuracy"] = round(float(score), 4)
            comparatif[key] = metrics

            if score > meilleur_score:
                meilleur_score = score
                meilleur_modele = modele

        baseline = ModeleML(algorithme="Baseline (classe majoritaire)")
        baseline._modele_entraine = DummyClassifier().fit(X_train, y_train)
        comparatif["baseline"] = self.evaluer(baseline, X_test, y_test)

        if meilleur_modele is not None:
            target = Path(output_dir) if output_dir else config.model_dir()
            model_path = str(target / config.model_path().name)
            self.sauvegarder(meilleur_modele, model_path)
            metrics_path = target / config.report_path().name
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
        default=str(config.DEFAULT_DATASET),
        help="Chemin vers le dataset CSV",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Dossier de sauvegarde du modèle et du rapport d'évaluation",
    )
    args = parser.parse_args()

    dataset = Dataset(args.dataset)
    dataset.importer()
    dataset.nettoyer()

    entraineur = EntraineurML()
    comparatif = entraineur.comparer_algorithmes(dataset, output_dir=args.output_dir)
    print(json.dumps(comparatif, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
