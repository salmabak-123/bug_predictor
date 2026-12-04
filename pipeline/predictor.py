from __future__ import annotations

from typing import Any, Dict, List

from core.entities import CodeSource, Prediction
from core.model import ModeleML
from core.singleton import ModelRegistrySingleton
from utils.feature_extractor import ExtracteurFeatures
from utils.git_analyzer import AnalyseurGit


class AnalyseurCode:
    """Analyse un fichier, un extrait de code ou un dépôt Git et produit les prédictions triées."""

    def __init__(self, modele: ModeleML | None = None) -> None:
        self._modele = modele or ModelRegistrySingleton().get_model()
        self._extracteur = ExtracteurFeatures()

    def analyser(self, code: CodeSource) -> Prediction:
        if not code.valider():
            raise ValueError(f"Code source invalide ou vide pour '{code.nom_fichier}'.")

        try:
            metrics_dict = self._extracteur.extraire_dictionnaire(
                code.contenu, git_metrics=code.historique_git
            )
        except (RecursionError, MemoryError) as exc:
            raise ValueError(f"Code trop imbriqué pour '{code.nom_fichier}'.") from exc
        probabilite = self._modele.predire(metrics_dict)
        return Prediction(
            nom_fichier=code.nom_fichier,
            probabilite_bug=probabilite,
            details_metriques=metrics_dict,
        )

    def analyser_lot(self, codes: List[CodeSource]) -> Dict[str, Any]:
        predictions: List[Dict[str, Any]] = []
        erreurs: List[Dict[str, str]] = []

        for item in codes:
            try:
                pred = self.analyser(item)
                predictions.append(pred.retourner_resultat())
            except ValueError as exc:
                erreurs.append({"nom_fichier": item.nom_fichier, "erreur": str(exc)})

        # À probabilité égale, le fichier le plus souvent corrigé passe en premier.
        predictions.sort(
            key=lambda x: (x["probabilite_bug"], x["metriques"]["bugfix_commit_count"]),
            reverse=True,
        )
        return {
            "total_analyses": len(predictions),
            "total_erreurs": len(erreurs),
            "predictions": predictions,
            "erreurs": erreurs,
        }

    def analyser_depot_git(self, chemin_depot: str) -> Dict[str, Any]:
        analyseur_git = AnalyseurGit(chemin_depot)
        fichiers = analyseur_git.recuperer_fichiers()
        if not fichiers:
            raise ValueError("Aucun fichier Python (.py) trouvé dans ce dépôt Git.")
        rapport = self.analyser_lot(fichiers)
        rapport["fichiers_a_risque"] = sum(
            p["niveau_risque"] == "Élevé" for p in rapport["predictions"]
        )
        rapport["contenus"] = {f.nom_fichier: f.contenu for f in fichiers}
        return rapport
