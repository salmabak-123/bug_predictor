from __future__ import annotations

import ast
import io
import tokenize
from typing import Dict, List

try:
    from radon.complexity import cc_visit as _radon_cc_visit
    from radon.raw import analyze as _radon_raw_analyze
    HAS_RADON = True
except ImportError:
    HAS_RADON = False

from core.entities import Dataset


class ExtracteurFeatures:
    """Extrait les métriques statiques AST & Radon d'un code source Python."""

    def compter_lignes(self, code: str) -> Dict[str, float]:
        if HAS_RADON:
            raw = _radon_raw_analyze(code)
            total_loc = max(int(raw.loc), 1)
            sloc = int(raw.sloc)
            comments = int(raw.comments)
        else:
            lines = code.splitlines()
            total_loc = max(len(lines), 1)
            comments = sum(
                1
                for tok in tokenize.generate_tokens(io.StringIO(code).readline)
                if tok.type == tokenize.COMMENT
            )
            sloc = max(
                sum(1 for line in lines if line.strip() and not line.strip().startswith("#")),
                1,
            )

        return {
            "loc": float(total_loc),
            "sloc": float(sloc),
            "comment_ratio": round(comments / total_loc, 4),
        }

    def compter_fonctions(self, code: str) -> int:
        tree = ast.parse(code)
        return sum(
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            for node in ast.walk(tree)
        )

    def compter_classes(self, code: str) -> int:
        tree = ast.parse(code)
        return sum(isinstance(node, ast.ClassDef) for node in ast.walk(tree))

    def compter_conditions(self, code: str) -> int:
        tree = ast.parse(code)
        return sum(isinstance(node, (ast.If, ast.IfExp)) for node in ast.walk(tree))

    def compter_boucles(self, code: str) -> int:
        tree = ast.parse(code)
        return sum(
            isinstance(node, (ast.For, ast.AsyncFor, ast.While))
            for node in ast.walk(tree)
        )

    def calculer_complexite(self, code: str) -> float:
        if HAS_RADON:
            blocks = _radon_cc_visit(code)
            if not blocks:
                return 1.0
            return round(sum(b.complexity for b in blocks) / len(blocks), 4)

        tree = ast.parse(code)
        branches = sum(
            isinstance(n, (ast.If, ast.IfExp, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler))
            for n in ast.walk(tree)
        )
        funcs = max(self.compter_fonctions(code), 1)
        return round(1.0 + branches / funcs, 4)

    def extraire_dictionnaire(
        self, code: str, git_metrics: Dict[str, float] | None = None
    ) -> Dict[str, float]:
        lines = self.compter_lignes(code)
        git = git_metrics or {}
        return {
            "loc": lines["loc"],
            "sloc": lines["sloc"],
            "comment_ratio": lines["comment_ratio"],
            "num_functions": float(self.compter_fonctions(code)),
            "num_classes": float(self.compter_classes(code)),
            "num_conditions": float(self.compter_conditions(code)),
            "num_loops": float(self.compter_boucles(code)),
            "cyclomatic_complexity": self.calculer_complexite(code),
            "commit_count": float(git.get("commit_count", 1.0)),
            "bugfix_commit_count": float(git.get("bugfix_commit_count", 0.0)),
            "author_count": float(git.get("author_count", 1.0)),
        }

    def extraire(self, code: str, git_metrics: Dict[str, float] | None = None) -> List[float]:
        d = self.extraire_dictionnaire(code, git_metrics=git_metrics)
        return [d[col] for col in Dataset.FEATURE_COLUMNS]
