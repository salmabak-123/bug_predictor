from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd


def generate_synthetic_defect_dataset(
    output_csv: str = "data/processed/bug_metrics_sample.csv",
    n_samples: int = 1200,
    random_state: int = 42,
) -> str:
    """
    Génère un jeu de données tabulaire réaliste de métriques logicielles
    (structure compatible avec les métriques extraites de Defectors / AST / Radon / Git).
    """
    rng = np.random.default_rng(random_state)

    loc = rng.integers(15, 950, size=n_samples)
    sloc = np.maximum(10, (loc * rng.uniform(0.65, 0.92, size=n_samples)).astype(int))
    comment_ratio = np.round(rng.uniform(0.0, 0.35, size=n_samples), 4)
    num_functions = np.maximum(1, (sloc / rng.uniform(12, 35, size=n_samples)).astype(int))
    num_classes = rng.integers(0, 6, size=n_samples)
    num_conditions = rng.integers(0, 35, size=n_samples)
    num_loops = rng.integers(0, 18, size=n_samples)
    cyclomatic_complexity = np.round(
        1.0 + 0.45 * num_conditions + 0.55 * num_loops + rng.normal(0, 1.2, size=n_samples),
        2,
    )
    cyclomatic_complexity = np.clip(cyclomatic_complexity, 1.0, 45.0)

    commit_count = rng.integers(1, 60, size=n_samples)
    bugfix_commit_count = np.minimum(
        commit_count, rng.binomial(n=np.maximum(1, commit_count // 2), p=0.28)
    )
    author_count = np.minimum(commit_count, rng.integers(1, 10, size=n_samples))

    risk_logit = (
        -3.2
        + 0.0035 * loc
        + 0.14 * cyclomatic_complexity
        + 0.06 * num_conditions
        + 0.08 * num_loops
        + 0.04 * commit_count
        + 0.38 * bugfix_commit_count
        + 0.12 * author_count
        - 2.4 * comment_ratio
    )
    probs = 1.0 / (1.0 + np.exp(-risk_logit))
    is_buggy = rng.binomial(1, probs)

    df = pd.DataFrame(
        {
            "loc": loc,
            "sloc": sloc,
            "comment_ratio": comment_ratio,
            "num_functions": num_functions,
            "num_classes": num_classes,
            "num_conditions": num_conditions,
            "num_loops": num_loops,
            "cyclomatic_complexity": cyclomatic_complexity,
            "commit_count": commit_count,
            "bugfix_commit_count": bugfix_commit_count,
            "author_count": author_count,
            "is_buggy": is_buggy,
        }
    )

    out_path = Path(output_csv)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
    return str(out_path)


def ensure_default_dataset(csv_path: str = "data/processed/bug_metrics_sample.csv") -> str:
    path = Path(csv_path)
    if not path.exists():
        return generate_synthetic_defect_dataset(csv_path)
    return str(path)
