"""Regression tests for hunk-header recounting and language-aware testing job selection."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from app.agents import fix_generator
from app.agents.schemas import PatchOutput
from app.core.errors import AppError
from app.graph.testing_subgraph import _interpret_completed_job, _select_language_jobs
from app.mcp.patch_applier import apply_file_patch, parse_unified_diff


def test_normalize_hunk_headers_fixes_off_by_one_counts_without_weakening_validation() -> None:
    original = "line1\nold = 1\nline3\n"
    off_by_one_diff = (
        "--- a/app.py\n"
        "+++ b/app.py\n"
        "@@ -1,2 +1,2 @@\n"
        " line1\n"
        "-old = 1\n"
        "+new = 2\n"
        " line3\n"
    )
    repaired = fix_generator._normalize_hunk_headers(off_by_one_diff)
    assert "@@ -1,3 +1,3 @@" in repaired
    patches = parse_unified_diff(repaired)
    assert apply_file_patch(original, patches[0]) == "line1\nnew = 2\nline3\n"


def test_normalize_hunk_headers_preserves_invalid_lines_for_strict_rejection() -> None:
    bad_diff = "--- a/app.py\n+++ b/app.py\n@@ -1,1 +1,1 @@\nNOT_A_VALID_DIFF_LINE\n"
    repaired = fix_generator._normalize_hunk_headers(bad_diff)
    with pytest.raises(AppError, match="Invalid hunk line prefix"):
        parse_unified_diff(repaired)


@pytest.mark.asyncio
async def test_fix_generator_retries_once_on_parse_error(monkeypatch: pytest.MonkeyPatch) -> None:
    bad_diff = "--- a/app.py\n+++ b/app.py\n@@ -1,1 +1,1 @@\nBAD_LINE\n"
    good_diff = "--- a/app.py\n+++ b/app.py\n@@ -1,1 +1,1 @@\n-x = 1\n+x = 2\n"
    invoke_mock = AsyncMock(
        side_effect=[
            (PatchOutput(status="patch_generated", unified_diff=bad_diff), {}),
            (PatchOutput(status="patch_generated", unified_diff=good_diff), {}),
        ]
    )
    monkeypatch.setattr(fix_generator, "invoke_chat", invoke_mock)

    out = await fix_generator.fix_generator_node(
        {
            "user_request": "Fix x",
            "retrieved_chunks": ["FILE: app.py:1-1\nx = 1"],
            "findings": [{"severity": "high", "title": "Bug"}],
        }
    )
    assert out["proposed_patch_status"] == "patch_generated"
    assert invoke_mock.await_count == 2


def test_select_language_jobs_matches_repo_extensions() -> None:
    jsx_state = {"retrieved_chunks": ["FILE: UserList.jsx:1-20 (UserList)\nexport default function UserList() {}"]}
    assert _select_language_jobs(jsx_state, include_tests=False) == ["js_static", "semgrep_scan"]
    assert _select_language_jobs(jsx_state, include_tests=True) == ["js_static", "semgrep_scan"]

    sql_state = {"retrieved_chunks": ["FILE: employees.sql:1-20 (block)\nSELECT 1;"]}
    assert _select_language_jobs(sql_state, include_tests=False) == ["semgrep_scan"]
    assert _select_language_jobs(sql_state, include_tests=True) == ["semgrep_scan"]

    py_state = {"retrieved_chunks": ["FILE: main.py:1-20 (app)\nx = 1"], "run_concolic": True}
    assert _select_language_jobs(py_state, include_tests=False) == ["python_static", "semgrep_scan"]
    assert _select_language_jobs(py_state, include_tests=True) == [
        "python_static",
        "python_test",
        "python_concolic",
    ]


def test_interpret_completed_job_handles_benign_skips_honestly() -> None:
    outcome, info = _interpret_completed_job("j1", "python_test", {"exit_code": 5, "stdout": "no tests ran"}, 1)
    assert outcome == "skipped"
    assert info is not None and "No pytest tests" in info["limitation"]

    outcome2, info2 = _interpret_completed_job(
        "j2",
        "js_static",
        {"exit_code": 2, "stderr": "ESLint couldn't find an eslint.config.(js|mjs|cjs) file."},
        0,
    )
    assert outcome2 == "skipped"
    assert info2 is not None and "eslint.config" in info2["limitation"]

    outcome3, info3 = _interpret_completed_job(
        "j3",
        "python_concolic",
        {"exit_code": 2, "stderr": "Could not import your code: ModuleNotFoundError: fastapi"},
        1,
    )
    assert outcome3 == "skipped"
    assert info3 is not None and "CrossHair skipped" in info3["limitation"]

    outcome4, info4 = _interpret_completed_job(
        "j4",
        "python_test",
        {
            "exit_code": 2,
            "stdout": (
                "ModuleNotFoundError: No module named 'fastapi'\n"
                "ERROR backend/tests/test_youtube.py\n"
                "Interrupted: 1 error during collection"
            ),
        },
        1,
    )
    assert outcome4 == "skipped"
    assert info4 is not None and "fastapi" in info4["limitation"]
    assert "offline sandbox" in info4["limitation"]


def test_build_unified_diff_from_edits_is_deterministic_and_strict() -> None:
    from app.agents.schemas import FileEdit

    base = {"UserList.jsx": "const a = 1;\nsetUsers(users);\nexport default UserList;\n"}
    diff, errors = fix_generator._build_unified_diff_from_edits(
        [FileEdit(file_path="UserList.jsx", old_code="setUsers(users);", new_code="setUsers(updatedUsers);")],
        base,
    )
    assert errors == []
    patches = parse_unified_diff(diff)
    assert apply_file_patch(base["UserList.jsx"], patches[0]) == (
        "const a = 1;\nsetUsers(updatedUsers);\nexport default UserList;\n"
    )

    # Ambiguous match must fail closed
    _, amb_errors = fix_generator._build_unified_diff_from_edits(
        [FileEdit(file_path="a.py", old_code="x = 1", new_code="x = 2")],
        {"a.py": "x = 1\nx = 1\n"},
    )
    assert amb_errors and "ambiguous" in amb_errors[0]

    # Traversal path must fail closed
    _, trav_errors = fix_generator._build_unified_diff_from_edits(
        [FileEdit(file_path="../secret.py", old_code="a", new_code="b")],
        {"../secret.py": "a"},
    )
    assert trav_errors and "Unsafe edit target path" in trav_errors[0]

    # Truncated Python edit producing invalid syntax must fail closed
    _, syn_errors = fix_generator._build_unified_diff_from_edits(
        [FileEdit(file_path="main.py", old_code="def f():\n    pass\n", new_code="def f(\n")],
        {"main.py": "def f():\n    pass\n"},
    )
    assert syn_errors and "invalid Python syntax" in syn_errors[0]


@pytest.mark.asyncio
async def test_aggregate_report_deduplicates_execution_limitations() -> None:
    from app.agents.manager import aggregate_report_node

    out = await aggregate_report_node(
        {
            "findings": [],
            "execution_limitations": [
                "ESLint skipped.",
                "ESLint skipped.",
                "Timeout expired.",
                "Timeout expired.",
                "  ",
            ],
            "test_summary": {"verification_status": "incomplete"},
        }
    )
    assert out["final_report"]["execution_limitations"] == ["ESLint skipped.", "Timeout expired."]


def test_build_unified_diff_preserves_trailing_blank_context_lines() -> None:
    from app.agents.schemas import FileEdit

    src = "x = 1\ny = 2\n\n\n"
    diff, errors = fix_generator._build_unified_diff_from_edits(
        [FileEdit(file_path="a.py", old_code="x = 1", new_code="x = 9")],
        {"a.py": src},
    )
    assert errors == []
    patches = parse_unified_diff(diff)
    assert apply_file_patch(src, patches[0]) == "x = 9\ny = 2\n\n\n"


def test_route_approval_always_enters_confirm_pr_when_patch_exists() -> None:
    from app.graph import main_graph

    state = {"proposed_patch_diff": "--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n-x=1\n+x=2", "include_docs": False}
    assert main_graph._route_approval(state) == "confirm_pr"


def test_deduplicate_contained_chunks_removes_nested_overlap() -> None:
    from app.agents.codebase import _deduplicate_contained_chunks

    chunks = [
        {"id": "1", "file_path": "UserList.jsx", "start_line": 1, "end_line": 2, "symbol_name": "module"},
        {"id": "2", "file_path": "UserList.jsx", "start_line": 3, "end_line": 48, "symbol_name": "UserList"},
        {"id": "3", "file_path": "UserList.jsx", "start_line": 11, "end_line": 20, "symbol_name": "fetchUsers"},
        {"id": "4", "file_path": "UserList.jsx", "start_line": 22, "end_line": 28, "symbol_name": "deleteUser"},
        {"id": "5", "file_path": "other.py", "start_line": 11, "end_line": 20, "symbol_name": "other"},
    ]
    deduped = _deduplicate_contained_chunks(chunks)
    assert [c["id"] for c in deduped] == ["1", "2", "5"]


@pytest.mark.asyncio
async def test_human_approval_node_skips_replace_when_resuming_approved_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Invariant: LangGraph re-runs interrupt() nodes on resume; never replace an approved row."""
    from uuid import uuid4

    from app.graph import main_graph

    class _Cursor:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def execute(self, *args, **kwargs):
            return None

        async def fetchone(self):
            return ("approved", "devpilot/run-1234", "Fix bugs", "sha256abc")

    class _Conn:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        def cursor(self):
            return _Cursor()

    class _Pool:
        def connection(self):
            return _Conn()

    replace_mock = AsyncMock()
    monkeypatch.setattr(main_graph, "get_pool", lambda: _Pool())
    monkeypatch.setattr(main_graph, "create_or_replace_pending_approval", replace_mock)
    monkeypatch.setattr(main_graph, "interrupt", lambda _payload: {"decision": "approve"})

    out = await main_graph.human_approval_node(
        {
            "run_id": str(uuid4()),
            "user_id": str(uuid4()),
            "commit_sha": "abc123",
            "user_request": "Fix bug",
            "proposed_patch_diff": "--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n-x=1\n+x=2",
        }
    )
    assert out == {"pr_approval_status": "approved"}
    assert replace_mock.await_count == 0


def test_pack_context_batches_covers_multiple_chunks_under_tpm_cap() -> None:
    from app.agents.context_packing import pack_context_batches

    chunks = ["a" * 6000, "b" * 6000, "c" * 6000, "d" * 6000]
    batches, lims, too_large = pack_context_batches(
        chunks, max_chars=10000, max_batches=3, agent_name="Bug detection"
    )
    assert too_large is False
    assert len(batches) == 3
    assert any("3 of 4" in note for note in lims)


def test_build_unified_diff_from_edits_catches_truncated_jsx() -> None:
    from app.agents.schemas import FileEdit

    _, errors = fix_generator._build_unified_diff_from_edits(
        [
            FileEdit(
                file_path="UserList.jsx",
                old_code="<button onClick={deleteUser(user.id)}>Delete</button>",
                new_code="<button onClick={() => deleteUser(",
            )
        ],
        {"UserList.jsx": "export default function UserList() { return <button onClick={deleteUser(user.id)}>Delete</button>; }\n"},
    )
    assert errors and "unbalanced" in errors[0]
