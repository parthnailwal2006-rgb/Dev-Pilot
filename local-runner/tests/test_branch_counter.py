"""Unit tests for the scoped AST branch counter."""

from __future__ import annotations

from pathlib import Path

import pytest

from runner.branch_counter import (
    BRANCH_CAP,
    classify_python_file,
    classify_python_source,
)


def test_simple_straight_line_function_has_zero_branches() -> None:
    src = """
def add(a: int, b: int) -> int:
    return a + b
"""
    result = classify_python_source(src)
    assert result["skipped"] == []
    assert result["eligible"] == [{"name": "add", "line": 2, "branches": 0}]


def test_branch_cap_boundary_10_eligible_11_skipped() -> None:
    ten_ifs = "\n".join(f"    if x == {i}: return {i}" for i in range(10))
    eleven_ifs = "\n".join(f"    if x == {i}: return {i}" for i in range(11))
    src = f"""
def exactly_ten(x):
{ten_ifs}
    return -1

def eleven_branches(x):
{eleven_ifs}
    return -1
"""
    result = classify_python_source(src, cap=BRANCH_CAP)
    assert [f["name"] for f in result["eligible"]] == ["exactly_ten"]
    assert result["eligible"][0]["branches"] == 10
    assert [f["name"] for f in result["skipped"]] == ["eleven_branches"]
    assert result["skipped"][0]["branches"] == 11
    assert "exceeds_branch_cap" in result["skipped"][0]["reason"]


def test_nested_functions_counted_independently() -> None:
    src = """
def outer(x):
    if x > 0:
        pass
    def inner(y):
        if y > 0:
            pass
        if y > 1:
            pass
        return y
    return inner(x)
"""
    result = classify_python_source(src)
    counts = {f["name"]: f["branches"] for f in result["eligible"]}
    assert counts == {"outer": 1, "inner": 2}


def test_nested_class_and_lambda_excluded_from_outer() -> None:
    src = """
def outer(items):
    fn = lambda x: x if x > 0 else 0
    class Helper:
        def method(self, z):
            if z:
                return 1
            return 0
    return fn(Helper().method(items))
"""
    result = classify_python_source(src)
    counts = {f["name"]: f["branches"] for f in result["eligible"]}
    assert counts == {"outer": 0, "method": 1}


def test_match_case_and_comprehension_and_boolop_counted() -> None:
    src = """
def analyze(val, items):
    evens = [x for x in items if x % 2 == 0 if x > 0]
    match val:
        case 1:
            return 1
        case 2 if len(evens) > 0 and val > 0:
            return 2
        case _:
            return 0
"""
    result = classify_python_source(src)
    # 2 comprehension ifs + 2 non-wildcard cases + 1 BoolOp (and -> +1) = 5
    assert result["eligible"] == [{"name": "analyze", "line": 2, "branches": 5}]


def test_syntax_error_is_skipped_gracefully(tmp_path: Path) -> None:
    bad_file = tmp_path / "broken.py"
    bad_file.write_text("def broken(:\n    pass\n", encoding="utf-8")
    result = classify_python_file(bad_file)
    assert result["eligible"] == []
    assert len(result["skipped"]) == 1
    assert result["skipped"][0]["reason"] == "syntax_error"
    assert result["skipped"][0]["name"] == "broken.py"


def test_negative_cap_rejected() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        classify_python_source("def f(): pass\n", cap=-1)


def test_nul_byte_source_is_skipped_gracefully() -> None:
    result = classify_python_source("def f():\x00 pass\n", file_label="nul.py")
    assert result["eligible"] == []
    assert len(result["skipped"]) == 1
    assert result["skipped"][0]["name"] == "nul.py"
    assert result["skipped"][0]["reason"] in {"syntax_error", "invalid_source"}


@pytest.mark.parametrize(
    ("branch_count", "expected_eligible"),
    [
        (0, True),
        (1, True),
        (9, True),
        (10, True),
        (11, False),
        (15, False),
    ],
)
def test_branch_cap_boundary_values(branch_count: int, expected_eligible: bool) -> None:
    ifs = "\n".join(f"    if x == {i}: return {i}" for i in range(branch_count))
    src = f"def fn(x):\n{ifs}\n    return -1\n" if ifs else "def fn(x):\n    return -1\n"
    result = classify_python_source(src, cap=BRANCH_CAP)
    if expected_eligible:
        assert [f["name"] for f in result["eligible"]] == ["fn"]
        assert result["eligible"][0]["branches"] == branch_count
        assert result["skipped"] == []
    else:
        assert result["eligible"] == []
        assert [f["name"] for f in result["skipped"]] == ["fn"]
        assert result["skipped"][0]["branches"] == branch_count
        assert "exceeds_branch_cap" in result["skipped"][0]["reason"]


def test_branch_cap_property_based_hypothesis() -> None:
    hypothesis = pytest.importorskip("hypothesis")
    st = hypothesis.strategies

    @hypothesis.given(
        n_branches=st.integers(min_value=0, max_value=25),
        cap=st.integers(min_value=0, max_value=20),
    )
    def check_invariant(n_branches: int, cap: int) -> None:
        ifs = "\n".join(f"    if x == {i}: return {i}" for i in range(n_branches))
        src = f"def prop_fn(x):\n{ifs}\n    return -1\n" if ifs else "def prop_fn(x):\n    return -1\n"
        result = classify_python_source(src, cap=cap)
        if n_branches <= cap:
            assert [f["name"] for f in result["eligible"]] == ["prop_fn"]
            assert result["eligible"][0]["branches"] == n_branches
            assert result["skipped"] == []
        else:
            assert result["eligible"] == []
            assert [f["name"] for f in result["skipped"]] == ["prop_fn"]
            assert result["skipped"][0]["branches"] == n_branches

    check_invariant()

