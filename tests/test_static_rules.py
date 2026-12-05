"""Tests unitaires des règles d'analyse statique."""
import pytest

from core.static_rules import diagnostiquer_bug

CASES = [
    ("def f():\n    while True:\n        pass\n", "Boucle infinie (non terminante)"),
    ("def f(a, b):\n    return a / b\n", "Division par zéro potentielle"),
    ("def f(a, b):\n    if b == 0:\n        return 0\n    return a / b\n", "Aucun bug détecté"),
    ("def f(x, items=[]):\n    return items\n", "Argument par défaut mutable"),
    ("def f():\n    return open('a.txt')\n",
     "Gestion d'exceptions manquante (I/O ou exécution)"),
    ("try:\n    x = 1\nexcept:\n    pass\n", "Capture d'exceptions trop large (except: nu)"),
    ("list = [1]\n", "Écrasement de nom builtin Python"),
    ("def f(:\n", "Erreur de syntaxe"),
]


@pytest.mark.parametrize("code, expected", CASES)
def test_rule(code, expected):
    assert diagnostiquer_bug(code, {"probabilite_bug": 0.1})["type_bug"] == expected
