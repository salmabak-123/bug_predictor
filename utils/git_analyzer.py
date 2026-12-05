from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List

try:
    from git import GitCommandError, InvalidGitRepositoryError, Repo
    HAS_GITPYTHON = True
except ImportError:
    Repo = None  # type: ignore
    GitCommandError = Exception  # type: ignore
    InvalidGitRepositoryError = Exception  # type: ignore
    HAS_GITPYTHON = False

from core.entities import CodeSource

BUGFIX_RE = re.compile(r"\b(fix|bug|error|issue|patch|defect|hotfix|crash)\b", re.IGNORECASE)


class AnalyseurGit:
    """Analyse l'historique d'un dépôt Git local ou distant pour extraire les métriques de risque."""

    def __init__(self, chemin_depot: str) -> None:
        self._chemin_depot = chemin_depot
        self._temp_dir: str | None = None

    def _preparer_chemin(self) -> Path:
        if self._chemin_depot.startswith(("http://", "https://", "git@")):
            self._temp_dir = tempfile.mkdtemp(prefix="bug_predictor_repo_")
            if HAS_GITPYTHON:
                try:
                    Repo.clone_from(self._chemin_depot, self._temp_dir)
                except GitCommandError as exc:
                    self.nettoyer_temp()
                    raise ValueError(f"Impossible de cloner le dépôt : {exc}") from exc
            else:
                res = subprocess.run(
                    ["git", "clone", self._chemin_depot, self._temp_dir],
                    capture_output=True,
                    text=True,
                )
                if res.returncode != 0:
                    self.nettoyer_temp()
                    raise ValueError(f"Impossible de cloner le dépôt : {res.stderr}")
            return Path(self._temp_dir)

        p = Path(self._chemin_depot)
        if p.exists() and not (p / ".git").exists():
            raise ValueError(
                f"Ce dossier n'est pas la racine d'un dépôt Git : {self._chemin_depot}"
            )
        if not p.exists():
            raise FileNotFoundError(f"Dépôt introuvable : {self._chemin_depot}")
        return p

    def nettoyer_temp(self) -> None:
        if self._temp_dir and os.path.exists(self._temp_dir):
            shutil.rmtree(self._temp_dir, ignore_errors=True)
            self._temp_dir = None

    def extraire_historique(self) -> Dict[str, Dict[str, float]]:
        root = self._preparer_chemin()
        stats: Dict[str, Dict[str, object]] = {}

        if HAS_GITPYTHON:
            try:
                repo = Repo(str(root))
            except InvalidGitRepositoryError as exc:
                raise ValueError(f"Dépôt Git invalide : {self._chemin_depot}") from exc
            if not repo.head.is_valid():
                return {}
            for commit in repo.iter_commits():
                is_fix = bool(BUGFIX_RE.search(commit.message or ""))
                author = commit.author.email or commit.author.name or "unknown"
                for fpath in commit.stats.files.keys():
                    if not fpath.endswith(".py"):
                        continue
                    entry = stats.setdefault(
                        fpath, {"commit_count": 0, "bugfix_commit_count": 0, "authors": set()}
                    )
                    entry["commit_count"] = int(entry["commit_count"]) + 1
                    if is_fix:
                        entry["bugfix_commit_count"] = int(entry["bugfix_commit_count"]) + 1
                    entry["authors"].add(author)
        else:
            res = subprocess.run(
                ["git", "-C", str(root), "log", "--name-only", "--pretty=format:COMMIT|%ae|%s"],
                capture_output=True,
                text=True,
            )
            if res.returncode != 0:
                return {}
            current_author = "unknown"
            current_fix = False
            for line in res.stdout.splitlines():
                if line.startswith("COMMIT|"):
                    parts = line.split("|", 2)
                    current_author = parts[1] if len(parts) > 1 else "unknown"
                    msg = parts[2] if len(parts) > 2 else ""
                    current_fix = bool(BUGFIX_RE.search(msg))
                elif line.strip().endswith(".py"):
                    fp = line.strip()
                    entry = stats.setdefault(
                        fp, {"commit_count": 0, "bugfix_commit_count": 0, "authors": set()}
                    )
                    entry["commit_count"] = int(entry["commit_count"]) + 1
                    if current_fix:
                        entry["bugfix_commit_count"] = int(entry["bugfix_commit_count"]) + 1
                    entry["authors"].add(current_author)

        return {
            fp: {
                "commit_count": float(v["commit_count"]),
                "bugfix_commit_count": float(v["bugfix_commit_count"]),
                "author_count": float(len(v["authors"])),
            }
            for fp, v in stats.items()
        }

    def recuperer_fichiers(self) -> List[CodeSource]:
        try:
            hist = self.extraire_historique()
            root = Path(self._temp_dir or self._chemin_depot)
            result: List[CodeSource] = []
            for py_file in sorted(root.rglob("*.py")):
                relatif = py_file.relative_to(root)
                if any(part in {".git", ".venv", "venv"} for part in relatif.parts):
                    continue
                # Ne pas suivre un lien symbolique pointant hors du dépôt.
                if not py_file.resolve().is_relative_to(root.resolve()):
                    continue
                rel = relatif.as_posix()
                try:
                    content = py_file.read_text(encoding="utf-8-sig", errors="ignore")
                except OSError:
                    continue
                if not content.strip():
                    continue
                result.append(
                    CodeSource(
                        nom_fichier=rel,
                        contenu=content,
                        historique_git=hist.get(
                            rel, {"commit_count": 1.0, "bugfix_commit_count": 0.0, "author_count": 1.0}
                        ),
                    )
                )
            return result
        finally:
            self.nettoyer_temp()
