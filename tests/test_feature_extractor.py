import pytest
from core.entities import CodeSource, Dataset
from utils.feature_extractor import ExtracteurFeatures


def test_code_source_validation():
    valid_code = CodeSource(
        nom_fichier="valid.py",
        contenu="def add(a: int, b: int) -> int:\n    return a + b\n",
    )
    empty_code = CodeSource(nom_fichier="empty.py", contenu="   \n\t  ")
    broken_code = CodeSource(nom_fichier="broken.py", contenu="def broken(:\n    pass")

    assert valid_code.valider() is True
    assert empty_code.valider() is False
    assert broken_code.valider() is False


def test_extracteur_features_structure_and_counts():
    code = '''# Module de calcul
class Calculateur:
    def traiter(self, items):
        total = 0
        for item in items:
            if item > 10:
                total += item
            elif item > 0:
                total += 1
        while total > 100:
            total -= 10
        return total
'''
    extracteur = ExtracteurFeatures()
    metrics = extracteur.extraire_dictionnaire(
        code,
        git_metrics={"commit_count": 7.0, "bugfix_commit_count": 2.0, "author_count": 3.0},
    )

    assert metrics["num_classes"] == 1.0
    assert metrics["num_functions"] == 1.0
    assert metrics["num_conditions"] == 2.0  # if + elif
    assert metrics["num_loops"] == 2.0       # for + while
    assert metrics["cyclomatic_complexity"] >= 4.0
    assert metrics["loc"] >= metrics["sloc"] >= 1.0
    assert 0.0 < metrics["comment_ratio"] < 1.0
    assert metrics["commit_count"] == 7.0
    assert metrics["bugfix_commit_count"] == 2.0
    assert metrics["author_count"] == 3.0
    assert "bugfix_commit_count" not in Dataset.FEATURE_COLUMNS


def test_extracteur_vector_order_matches_dataset_columns():
    code = "def ping():\n    return 'pong'\n"
    extracteur = ExtracteurFeatures()
    d = extracteur.extraire_dictionnaire(code)
    vec = extracteur.extraire(code)

    assert len(vec) == len(Dataset.FEATURE_COLUMNS)
    assert vec == [d[col] for col in Dataset.FEATURE_COLUMNS]


def test_extracteur_syntax_error_raises():
    extracteur = ExtracteurFeatures()
    with pytest.raises(SyntaxError):
        extracteur.extraire("if True print('oops')")
