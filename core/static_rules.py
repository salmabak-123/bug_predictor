"""Règles d'analyse statique (AST) : diagnostic lisible, indépendant du modèle ML."""
from __future__ import annotations

import ast
from functools import lru_cache
from typing import Any, Dict, Tuple

RISKY_CALLS = frozenset({"open", "eval", "exec", "input", "compile"})
RISKY_ATTRS = frozenset(
    {"get", "post", "put", "delete", "request", "connect", "execute", "read", "write", "loads"}
)
BUILTINS_TO_AVOID = frozenset({
    "list", "dict", "set", "tuple", "len", "sum", "id", "type", "str", "int", "float",
    "input", "open",
})
BRANCH_TYPES = (ast.If, ast.For, ast.While, ast.AsyncFor, ast.With)
EXIT_TYPES = (ast.Break, ast.Return, ast.Raise)


def _has_loop_exit(node: ast.AST) -> bool:
    """Vérifie si une boucle contient une sortie directe hors des boucles internes."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, EXIT_TYPES):
            return True
        if isinstance(child, ast.Expr) and isinstance(child.value, ast.Call):
            func = child.value.func
            if isinstance(func, ast.Attribute) and func.attr in {"exit", "_exit"}:
                return True
            if isinstance(func, ast.Name) and func.id == "exit":
                return True
        if not isinstance(child, (ast.For, ast.While, ast.AsyncFor, ast.FunctionDef, ast.AsyncFunctionDef)):
            if _has_loop_exit(child):
                return True
    return False


def _is_always_true_test(test: ast.AST) -> bool:
    """Détecte les conditions toujours vraies (True, 1, chaînes non vides, tautologies simples)."""
    if isinstance(test, ast.Constant):
        return bool(test.value) is True
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not) and isinstance(test.operand, ast.Constant):
        return bool(test.operand.value) is False
    if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.Or) and len(test.values) == 2:
        left, right = test.values
        if isinstance(left, ast.Name) and isinstance(right, ast.UnaryOp) and isinstance(right.op, ast.Not):
            if isinstance(right.operand, ast.Name) and left.id == right.operand.id:
                return True
        if isinstance(right, ast.Name) and isinstance(left, ast.UnaryOp) and isinstance(left.op, ast.Not):
            if isinstance(left.operand, ast.Name) and right.id == left.operand.id:
                return True
    return False


def _is_simple_guard_if(node: ast.AST) -> bool:
    """Ignore les gardes simples de sortie (ex: if count == 5: break)."""
    if not isinstance(node, ast.If) or node.orelse:
        return False
    return len(node.body) == 1 and isinstance(node.body[0], EXIT_TYPES)


def _has_deep_nesting(node: ast.AST, depth: int = 0) -> bool:
    """Détecte au moins 2 niveaux d'imbrication de contrôle non triviaux."""
    if _is_simple_guard_if(node):
        return any(_has_deep_nesting(child, depth) for child in ast.iter_child_nodes(node))
    next_depth = depth + 1 if isinstance(node, BRANCH_TYPES) else depth
    if next_depth >= 2:
        return True
    return any(_has_deep_nesting(child, next_depth) for child in ast.iter_child_nodes(node))


def _is_guarded_denominator(tree: ast.AST, denom_name: str) -> bool:
    """Vérifie si une condition teste le dénominateur dans l'AST."""
    for node in ast.walk(tree):
        if isinstance(node, ast.If):
            for sub in ast.walk(node.test):
                if isinstance(sub, ast.Name) and sub.id == denom_name:
                    return True
    return False


@lru_cache(maxsize=256)
def _diagnostiquer_ast_cached(code: str) -> Tuple[str, str]:
    """Analyse statique en un seul passage avec mise en cache des snippets déjà vus."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return (
            "Erreur de syntaxe",
            f"Erreur de syntaxe Python (ligne {exc.lineno or '?'}): {exc.msg}.",
        )

    has_try_except = False
    has_bare_except = False
    has_io_or_exec = False
    has_mutable_default = False
    shadowed_builtin: str | None = None
    has_zero_div_risk = False
    max_func_len = 0

    for node in ast.walk(tree):
        if isinstance(node, ast.While) and not _has_loop_exit(node):
            if _is_always_true_test(node.test):
                return (
                    "Boucle infinie (non terminante)",
                    "La condition de la boucle while est toujours vraie et ne possède aucune sortie (break, return, raise ou exit).",
                )
            return (
                "Boucle potentiellement infinie",
                "La boucle while n'a pas de sortie explicite garantie dans son corps.",
            )

        if isinstance(node, ast.Try):
            has_try_except = True
            for handler in node.handlers:
                if handler.type is None:
                    has_bare_except = True

        elif isinstance(node, ast.Call):
            if (isinstance(node.func, ast.Name) and node.func.id in RISKY_CALLS) or (
                isinstance(node.func, ast.Attribute) and node.func.attr in RISKY_ATTRS
            ):
                has_io_or_exec = True

        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            longueur = (node.end_lineno or node.lineno) - node.lineno + 1
            if longueur > max_func_len:
                max_func_len = longueur

            all_defaults = list(node.args.defaults) + [d for d in node.args.kw_defaults if d is not None]
            for default in all_defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)) or (
                    isinstance(default, ast.Call)
                    and isinstance(default.func, ast.Name)
                    and default.func.id in {"list", "dict", "set"}
                ):
                    has_mutable_default = True

            for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
                if arg.arg in BUILTINS_TO_AVOID:
                    shadowed_builtin = arg.arg

        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in BUILTINS_TO_AVOID:
                    shadowed_builtin = target.id

        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)):
            if isinstance(node.right, ast.Constant) and node.right.value == 0:
                has_zero_div_risk = True
            elif isinstance(node.right, ast.Name) and not _is_guarded_denominator(tree, node.right.id):
                has_zero_div_risk = True

    if has_io_or_exec and not has_try_except:
        return (
            "Gestion d'exceptions manquante (I/O ou exécution)",
            "Appel d'entrée/sortie, réseau ou exécution sans bloc try/except pour intercepter les erreurs.",
        )
    if has_bare_except:
        return (
            "Capture d'exceptions trop large (except: nu)",
            "Un bloc 'except:' sans type d'exception masque silencieusement les erreurs critiques.",
        )
    if has_mutable_default:
        return (
            "Argument par défaut mutable",
            "Une valeur par défaut mutable ([], {}, set()) est partagée entre les appels et provoque des effets de bord.",
        )
    if shadowed_builtin:
        return (
            "Écrasement de nom builtin Python",
            f"Le nom intégré '{shadowed_builtin}' est redéfini comme variable ou paramètre, risquant de casser les appels natifs.",
        )
    if max_func_len > 40:
        return (
            "Fonction trop longue / Couplage élevé",
            f"Une fonction atteint {max_func_len} lignes, augmentant la complexité de maintenance et le risque d'états incohérents.",
        )
    if _has_deep_nesting(tree):
        return (
            "Complexité conditionnelle / Boucles imbriquées",
            "Plusieurs niveaux de conditions ou boucles imbriquées augmentent les cas limites et les erreurs de logique.",
        )
    if has_zero_div_risk:
        return (
            "Division par zéro potentielle",
            "Une opération de division ou modulo utilise un dénominateur dynamique non vérifié (risque de ZeroDivisionError).",
        )

    return ("Aucun bug détecté", "")


def diagnostiquer_bug(code: str, resultat: Dict[str, Any]) -> Dict[str, str]:
    """Combine le diagnostic AST mis en cache avec la probabilité issue du modèle ML."""
    prob = float(resultat.get("probabilite_bug", 0.0) or 0.0)
    try:
        type_bug, detail_bug = _diagnostiquer_ast_cached(code)
    except (ValueError, RecursionError, MemoryError):
        type_bug, detail_bug = "Analyse impossible", "Code trop complexe ou illisible."
    if not detail_bug:
        detail_bug = (
            "Les règles d'analyse statique ne signalent rien "
            f"(score de risque ML : {prob * 100:.1f}%)."
        )
    return {
        "type_bug": type_bug,
        "detail_bug": detail_bug,
    }
