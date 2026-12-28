"""Invariant regression tests from the full-codebase Audit.md pass (2026-12-28)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from app.agents.context_packing import pack_context_chunks
from app.agents.manager import _finding_dedup_key, aggregate_report_node
from app.core.errors import AppError
from app.core.logging_config import mask_secrets
from app.eval.run_eval import compute_retrieval_metrics
from app.graph.testing_subgraph import _interpret_completed_job
from app.mcp.github_read import _validate_repo_full_name
from app.mcp.patch_applier import build_files_to_commit_from_diff


@pytest.mark.unit
@pytest.mark.asyncio
async def test_stale_verified_failure_excluded_when_later_iteration_passes() -> None:
    report = (
        await aggregate_report_node(
            {
                "findings": [
                    {
                        "category": "verified_failure",
                        "source_tool": "pytest",
                        "evidence_verified": True,
                        "title": "old failure",
                        "iteration": 1,
                    }
                ],
                "test_summary": {
                    "iteration": 2,
                    "failed": 0,
                    "executed": 3,
                    "verification_status": "verified",
                },
                "verification_status": "verified",
            }
        )
    )["final_report"]
    assert report["verified_failures"] == []
    assert len(report["resolved_findings"]) == 1


@pytest.mark.unit
def test_finding_dedup_key_preserves_distinct_verified_failures() -> None:
    f1 = {
        "category": "verified_failure",
        "source_tool": "pytest",
        "title": "python_test reported failures",
        "file_path": "",
        "evidence": "AssertionError: A",
        "iteration": 1,
    }
    f2 = {**f1, "evidence": "KeyError: B", "iteration": 2}
    assert _finding_dedup_key(f1) != _finding_dedup_key(f2)


@pytest.mark.unit
def test_pack_context_chunks_list_avoids_delimiter_collision() -> None:
    chunk_with_sep = "FILE: README.md:1-50\nIntro\n\n---\n\n" + ("x" * 5000)
    packed, limits, too_large = pack_context_chunks(
        [chunk_with_sep],
        max_chars=4000,
        agent_name="Doc",
    )
    assert too_large is True
    assert packed == ""
    assert limits


@pytest.mark.unit
def test_interpret_completed_job_fails_closed_on_malformed_fields_with_passed_true() -> None:
    outcome, finding = _interpret_completed_job(
        "j1",
        "python_test",
        {"passed": True, "failed_count": "corrupt"},
        1,
    )
    assert outcome == "invalid"
    assert finding is None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_new_file_patch_rejects_existing_path(monkeypatch: pytest.MonkeyPatch) -> None:
    diff = "--- /dev/null\n+++ b/src/app.py\n@@ -0,0 +1,1 @@\n+print('wiped')\n"
    monkeypatch.setattr("app.mcp.patch_applier.get_branch_head_sha", AsyncMock(return_value="abc123"))
    monkeypatch.setattr("app.mcp.patch_applier.get_file_content", AsyncMock(return_value="real code\n"))
    with pytest.raises(AppError) as exc:
        await build_files_to_commit_from_diff(
            diff_text=diff,
            token="tok",
            full_name="owner/repo",
            default_branch="main",
            expected_commit_sha="abc123",
        )
    assert exc.value.code == "PATCH_APPLY_FAILED"


@pytest.mark.unit
@pytest.mark.parametrize("bad", ["owner/repo?x=1", "owner/repo#frag", "owner/repo%2f.."])
def test_validate_repo_full_name_rejects_url_metacharacters(bad: str) -> None:
    with pytest.raises(AppError) as exc:
        _validate_repo_full_name(bad)
    assert exc.value.code == "INVALID_REPO"


@pytest.mark.unit
def test_compute_retrieval_metrics_rejects_non_positive_top_k() -> None:
    with pytest.raises(ValueError, match="top_k must be >= 1"):
        compute_retrieval_metrics(["a.py"], ["a.py"], top_k=0)


@pytest.mark.unit
def test_mask_secrets_redacts_postgres_url_password() -> None:
    masked = mask_secrets("postgresql://devuser:super_secret_pw@db.neon.tech/app")
    assert "super_secret_pw" not in masked
    assert "[REDACTED]" in masked
