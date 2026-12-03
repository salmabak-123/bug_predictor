from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
from sklearn.model_selection import train_test_split


@dataclass
class CodeSource:
    """Représente un fichier ou extrait de code Python à analyser."""

    nom_fichier: str
    contenu: str
    historique_git: Dict[str, float] = field(default_factory=dict)

    def valider(self) -> bool:
        """Vérifie que le code n'est pas vide et possède une syntaxe Python valide."""
        if not self.contenu or not self.contenu.strip():
            return False
        try:
            ast.parse(self.contenu)
            return True
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            return False


@dataclass
class Prediction:
    """Encapsule le résultat de prédiction de risque de bug pour un fichier."""

    nom_fichier: str
    probabilite_bug: float
    details_metriques: Dict[str, Any] = field(default_factory=dict)

    @property
    def niveau_risque(self) -> str:
        if self.probabilite_bug >= 0.70:
            return "Élevé"
        if self.probabilite_bug >= 0.40:
            return "Moyen"
        return "Faible"

    @property
    def est_a_risque(self) -> bool:
        return self.probabilite_bug >= 0.50

    def retourner_resultat(self) -> Dict[str, Any]:
        """Retourne la prédiction sous forme de dictionnaire sérialisable en JSON."""
        return {
            "nom_fichier": self.nom_fichier,
            "probabilite_bug": round(float(self.probabilite_bug), 4),
            "pourcentage_risque": round(float(self.probabilite_bug) * 100, 2),
            "niveau_risque": self.niveau_risque,
            "est_a_risque": self.est_a_risque,
            "metriques": self.details_metriques,
        }


class Dataset:
    """Encapsule le chargement, le nettoyage et la séparation d'un dataset de défauts."""

    FEATURE_COLUMNS: List[str] = [
        "loc",
        "sloc",
        "comment_ratio",
        "num_functions",
        "num_classes",
        "num_conditions",
        "num_loops",
        "cyclomatic_complexity",
    ]
    # Les métriques Git (commit_count, bugfix_commit_count, author_count) sont affichées
    # mais exclues du modèle : dans l'échantillon, elles sont calculées à partir des
    # lignes à prédire (fuite de données).
    TARGET_COLUMN: str = "is_buggy"

    def __init__(self, chemin: str) -> None:
        self._chemin: str = chemin
        self._donnees: Optional[pd.DataFrame] = None

    @property
    def donnees(self) -> pd.DataFrame:
        if self._donnees is None:
            raise ValueError("Le dataset n'a pas encore été importé. Appelez importer() d'abord.")
        return self._donnees

    def importer(self) -> pd.DataFrame:
        """Charge le fichier CSV depuis le chemin configuré."""
        self._donnees = pd.read_csv(self._chemin)
        return self._donnees

    def nettoyer(self) -> pd.DataFrame:
        """Supprime les doublons, impute les valeurs manquantes et filtre les valeurs aberrantes."""
        df = self.donnees.copy()
        df = df.drop_duplicates()

        for col in self.FEATURE_COLUMNS:
            if col not in df.columns:
                raise KeyError(f"Colonne '{col}' absente du dataset.")
            df[col] = pd.to_numeric(df[col], errors="coerce")
            median_val = df[col].median() if not df[col].dropna().empty else 0.0
            df[col] = df[col].fillna(median_val).clip(lower=0)

        if self.TARGET_COLUMN not in df.columns:
            raise KeyError(f"Colonne cible '{self.TARGET_COLUMN}' absente du dataset.")

        df = df.dropna(subset=[self.TARGET_COLUMN])
        df[self.TARGET_COLUMN] = df[self.TARGET_COLUMN].astype(int)
        self._donnees = df
        return self._donnees

    def pretraiter(self) -> Tuple[pd.DataFrame, pd.Series]:
        """Sépare les variables explicatives X et la cible y."""
        df = self.donnees
        X = df[self.FEATURE_COLUMNS].copy()
        y = df[self.TARGET_COLUMN].copy()
        return X, y

    def diviser(
        self, test_size: float = 0.2, random_state: int = 42
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
        """Effectue un découpage stratifié train/test."""
        X, y = self.pretraiter()
        stratify = y if y.nunique() > 1 and y.value_counts().min() >= 2 else None
        return train_test_split(
            X, y, test_size=test_size, random_state=random_state, stratify=stratify
        )
