from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd

from core.entities import Dataset
from utils.feature_extractor import ExtracteurFeatures


def _decode_content(val) -> str:
    if val is None:
        return ""
    if isinstance(val, (bytes, bytearray, memoryview)):
        return bytes(val).decode("utf-8", errors="ignore")
    if isinstance(val, str):
        return val
    return str(val)


def _extract_label(row: pd.Series) -> int:
    if "lines" in row and row["lines"] is not None:
        val = row["lines"]
        if hasattr(val, "tolist") and not isinstance(val, (str, bytes)):
            val = val.tolist()
        if isinstance(val, (list, tuple)):
            return 1 if len(val) > 0 else 0
        if isinstance(val, (int, float)) and not pd.isna(val):
            return 1 if float(val) > 0 else 0

    for col in ("is_buggy", "buggy", "label", "defect", "has_bug", "bug"):
        if col in row and row[col] is not None:
            val = row[col]
            if isinstance(val, bool):
                return int(val)
            if isinstance(val, (int, float)) and not pd.isna(val):
                return 1 if float(val) > 0 else 0
    return 0


def build_sample_from_time_split(
    time_split_dir: str,
    output_csv: str = "data/processed/defectors_time_sample.csv",
    max_rows_per_split: int = 1500,
) -> str:
    root = Path(time_split_dir)
    extractor = ExtracteurFeatures()
    rows_out = []
    skipped_empty = 0
    skipped_syntax = 0

    parquet_files = sorted(root.glob("*.parquet.gzip")) + sorted(root.glob("*.parquet"))
    if not parquet_files:
        raise FileNotFoundError(f"Aucun fichier .parquet trouvé dans {time_split_dir}")

    for pq_file in parquet_files:
        df = pd.read_parquet(pq_file)
        if max_rows_per_split and len(df) > max_rows_per_split:
            df = df.head(max_rows_per_split)

        commit_counts = {}
        bugfix_counts = {}
        if {"repo", "filepath", "commit"}.issubset(df.columns):
            has_bug = df["lines"].apply(
                lambda v: len(v.tolist() if hasattr(v, "tolist") else (v or [])) > 0
            ) if "lines" in df.columns else pd.Series(False, index=df.index)
            tmp = df[["repo", "filepath", "commit"]].copy()
            tmp["_has_bug"] = has_bug
            grp = tmp.groupby(["repo", "filepath"], dropna=False)
            commit_counts = grp["commit"].nunique().to_dict()
            bugfix_counts = grp["_has_bug"].sum().to_dict()

        for _, row in df.iterrows():
            code = _decode_content(row.get("content"))
            if not code.strip():
                skipped_empty += 1
                continue

            label = _extract_label(row)
            key = (row.get("repo"), row.get("filepath"))
            c_count = float(commit_counts.get(key, 1.0))
            b_count = float(bugfix_counts.get(key, float(label)))
            git_metrics = {
                "commit_count": max(c_count, 1.0),
                "bugfix_commit_count": max(b_count, 0.0),
                "author_count": 1.0,
            }

            try:
                metrics = extractor.extraire_dictionnaire(code, git_metrics=git_metrics)
                metrics["is_buggy"] = int(label)
                rows_out.append(metrics)
            except (SyntaxError, ValueError):
                skipped_syntax += 1
                continue

    if not rows_out:
        raise ValueError(
            f"Aucune ligne exploitable trouvée (vides={skipped_empty}, SyntaxError={skipped_syntax})."
        )

    out_df = pd.DataFrame(rows_out)[Dataset.FEATURE_COLUMNS + [Dataset.TARGET_COLUMN]]
    out_path = Path(output_csv)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(out_path, index=False)

    n_buggy = int(out_df["is_buggy"].sum())
    n_clean = int(len(out_df) - n_buggy)
    print(
        f"Échantillon enregistré : {out_path} ({len(out_df)} lignes : "
        f"{n_buggy} buggy, {n_clean} clean | ignorées vides={skipped_empty}, SyntaxError={skipped_syntax})"
    )
    return str(out_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Échantillonnage du dataset Defectors (split time)")
    parser.add_argument("--source", required=True, help="Chemin vers le dossier 'time'")
    parser.add_argument("--output", default="data/processed/defectors_time_sample.csv")
    parser.add_argument("--max-per-split", type=int, default=1500, help="Lignes max par fichier")
    args = parser.parse_args()
    build_sample_from_time_split(args.source, args.output, args.max_per_split)
