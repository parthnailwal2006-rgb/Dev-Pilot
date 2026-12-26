"""Deterministic AST branch counter for CrossHair admission gating.

Metric definition:
    Counts decision points inside a single function scope (starting at 0,
    so a straight-line function with no branches has 0 decision points).

Included decision points:
    - Conditional branches: ``if``, ``elif`` (represented as ``ast.If``),
      and ternary expressions (``ast.IfExp``).
    - Loops: ``for``, ``async for``, ``while``.
    - Exception handlers: ``except`` / ``except*`` (``ast.ExceptHandler``).
    - Boolean operators: ``and`` / ``or`` contribute ``len(values) - 1``
      additional short-circuit decision points.
    - Structural pattern matching: each ``ast.match_case`` that is not an
      unguarded wildcard (``case _:``).
    - Comprehension filters: each ``if`` clause in a list/set/dict
      comprehension or generator expression.

Excluded from the enclosing function's count:
    - Nested ``def`` / ``async def`` bodies (counted independently).
    - Nested ``class`` bodies (methods inside are counted independently).
    - ``lambda`` bodies (counted independently as separate callables).

Important limitation:
    This cap (default ``BRANCH_CAP = 10``) is a heuristic admission gate to
    reduce symbolic-execution blowup. It is NOT a formal upper bound on
    CrossHair's execution paths or runtime; always pair it with a hard timeout.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

BRANCH_CAP = 10


class _ScopedBranchVisitor(ast.NodeVisitor):
    """Counts decision points without descending into nested callable/class scopes."""

    def __init__(self) -> None:
        self.count = 0

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        # Do not descend into nested function definitions.
        return

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        # Do not descend into nested async function definitions.
        return

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        # Do not descend into nested class definitions.
        return

    def visit_Lambda(self, node: ast.Lambda) -> None:
        # Do not descend into lambda bodies.
        return

    def visit_If(self, node: ast.If) -> None:
        self.count += 1
        self.generic_visit(node)

    def visit_For(self, node: ast.For) -> None:
        self.count += 1
        self.generic_visit(node)

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        self.count += 1
        self.generic_visit(node)

    def visit_While(self, node: ast.While) -> None:
        self.count += 1
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        self.count += 1
        self.generic_visit(node)

    def visit_IfExp(self, node: ast.IfExp) -> None:
        self.count += 1
        self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> None:
        self.count += max(len(node.values) - 1, 0)
        self.generic_visit(node)

    def visit_match_case(self, node: ast.match_case) -> None:
        is_unguarded_wildcard = (
            isinstance(node.pattern, ast.MatchAs)
            and node.pattern.pattern is None
            and node.pattern.name is None
            and node.guard is None
        )
        if not is_unguarded_wildcard:
            self.count += 1
        self.generic_visit(node)

    def visit_comprehension(self, node: ast.comprehension) -> None:
        self.count += len(node.ifs)
        self.generic_visit(node)


def count_function_branches(node: ast.AST) -> int:
    """Count decision points in a single function scope.

    If ``node`` is a function definition (``FunctionDef`` or
    ``AsyncFunctionDef``), only its body is traversed so nested functions,
    classes, and lambdas do not inflate its count.
    """
    visitor = _ScopedBranchVisitor()
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        for stmt in node.body:
            visitor.visit(stmt)
    else:
        visitor.visit(node)
    return visitor.count


def classify_python_source(
    source: str,
    file_label: str = "<string>",
    cap: int = BRANCH_CAP,
) -> dict[str, list[dict[str, Any]]]:
    """Classify every function in Python source code against ``cap``."""
    if cap < 0:
        raise ValueError(f"Branch cap must be non-negative, got {cap}.")
    try:
        tree = ast.parse(source, filename=file_label)
    except SyntaxError as exc:
        return {
            "eligible": [],
            "skipped": [
                {
                    "name": file_label,
                    "line": exc.lineno or 1,
                    "branches": 0,
                    "reason": "syntax_error",
                }
            ],
        }
    except ValueError:
        return {
            "eligible": [],
            "skipped": [
                {
                    "name": file_label,
                    "line": 1,
                    "branches": 0,
                    "reason": "invalid_source",
                }
            ],
        }
    except RecursionError:
        return {
            "eligible": [],
            "skipped": [
                {
                    "name": file_label,
                    "line": 1,
                    "branches": 0,
                    "reason": "recursion_limit",
                }
            ],
        }

    eligible: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    try:
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                branches = count_function_branches(node)
                entry: dict[str, Any] = {
                    "name": node.name,
                    "line": node.lineno,
                    "branches": branches,
                }
                if branches <= cap:
                    eligible.append(entry)
                else:
                    entry["reason"] = f"exceeds_branch_cap ({branches} > {cap})"
                    skipped.append(entry)
    except RecursionError:
        return {
            "eligible": [],
            "skipped": [
                {
                    "name": file_label,
                    "line": 1,
                    "branches": 0,
                    "reason": "recursion_limit",
                }
            ],
        }

    eligible.sort(key=lambda item: (item["line"], item["name"]))
    skipped.sort(key=lambda item: (item["line"], item["name"]))
    return {"eligible": eligible, "skipped": skipped}


def classify_python_file(
    file_path: Path,
    cap: int = BRANCH_CAP,
) -> dict[str, list[dict[str, Any]]]:
    """Read and classify a Python file against the CrossHair branch cap."""
    try:
        source = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return {
            "eligible": [],
            "skipped": [
                {
                    "name": file_path.name,
                    "line": 1,
                    "branches": 0,
                    "reason": f"read_error: {type(exc).__name__}",
                }
            ],
        }
    return classify_python_source(source, file_label=file_path.name, cap=cap)
