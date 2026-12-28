"""Unit tests for Phase 12 evaluation harness and secret-redacted tracing."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.core.tracing import redact_text, sanitize_trace_payload
from app.eval.run_eval import (
    DEFAULT_DATASET_PATH,
    compare_with_baseline,
    compute_retrieval_metrics,
    evaluate,
    validate_dataset,
)


@pytest.mark.unit
def test_dataset_json_is_valid_and_has_broad_coverage() -> None:
    raw = json.loads(DEFAULT_DATASET_PATH.read_text(encoding="utf-8"))
    dataset = validate_dataset(raw)
    assert len(dataset) >= 20
    categories = {c.get("category") for c in dataset}
    assert {"authentication", "security", "database", "api", "frontend", "documentation", "testing"}.issubset(
        categories
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    "bad_dataset",
    [
        [],
        [{"id": "only-id"}],
        [
            {"id": "dup", "query": "q1", "expected_files": ["a.py"], "expect_docs": False},
            {"id": "dup", "query": "q2", "expected_files": ["b.py"], "expect_docs": False},
        ],
        [{"id": "bad-files", "query": "q", "expected_files": [], "expect_docs": False}],
        [{"id": "bad-flag", "query": "q", "expected_files": ["a.py"], "expect_docs": "yes"}],
    ],
)
def test_validate_dataset_rejects_malformed_inputs(bad_dataset: object) -> None:
    with pytest.raises((ValueError, TypeError)):
        validate_dataset(bad_dataset)


@pytest.mark.unit
def test_compute_retrieval_metrics_distinguishes_hit_rate_from_recall() -> None:
    # 1 of 4 expected files retrieved at rank 2 (plus duplicate entry ignored)
    metrics = compute_retrieval_metrics(
        retrieved_paths=["x.py", "a.py", "a.py", "y.py", "z.py", "w.py"],
        expected_files=["A.py", "b.py", "c.py", "d.py"],
        top_k=5,
    )
    assert metrics["hit_at_k"] == 1.0
    assert metrics["recall_at_k"] == pytest.approx(0.25)
    assert metrics["precision_at_k"] == pytest.approx(0.2)
    assert metrics["reciprocal_rank"] == pytest.approx(0.5)


@pytest.mark.unit
def test_compare_with_baseline_reports_signed_deltas() -> None:
    deltas = compare_with_baseline(
        {"recall_at_k": 0.75, "mrr_at_k": 0.5},
        {"recall_at_k": 0.60, "mrr_at_k": 0.7},
    )
    assert deltas == {"recall_at_k": 0.15, "mrr_at_k": -0.2}


@pytest.mark.unit
def test_tracing_redacts_secrets_and_db_credentials() -> None:
    raw = {
        "query": "check ghp_abcdefghijklmnopqrstuvwxyz1234",
        "dsn": "postgresql://admin:supersecret@db.neon.tech/app",
        "authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9",
        "nested": [{"note": "postgres://user:pw123@host/db"}],
    }
    sanitized = sanitize_trace_payload(raw)
    assert "ghp_" not in sanitized["query"]
    assert sanitized["dsn"] == "[REDACTED]"
    assert sanitized["authorization"] == "[REDACTED]"
    assert "pw123" not in sanitized["nested"][0]["note"]
    assert "lsv2_" not in redact_text("key=lsv2_pt_1234567890abcdefghij")


@pytest.mark.asyncio
async def test_evaluate_isolates_case_errors_and_persists_report(tmp_path: Path) -> None:
    dataset_file = tmp_path / "ds.json"
    dataset_file.write_text(
        json.dumps(
            [
                {
                    "id": "ok-case",
                    "category": "security",
                    "query": "find auth bugs",
                    "expected_files": ["backend/app/api/auth.py"],
                    "expect_docs": False,
                },
                {
                    "id": "fail-case",
                    "category": "database",
                    "query": "find db bugs",
                    "expected_files": ["backend/app/db/pool.py"],
                    "expect_docs": False,
                },
            ]
        ),
        encoding="utf-8",
    )
    out_file = tmp_path / "report.json"

    async def fake_search(repo_id: str, query: str, top_k: int) -> list[dict[str, str]]:
        if "db" in query:
            raise RuntimeError("transient search failure token=ghp_secretvalue123456")
        return [{"file_path": "backend/app/api/auth.py"}]

    fake_plan = AsyncMock(
        return_value={"include_docs": False, "gateway_meta": {"provider": "groq", "model": "test"}}
    )

    with (
        patch("app.eval.run_eval.init_pool", AsyncMock()),
        patch("app.eval.run_eval.close_pool", AsyncMock()) as close_mock,
        patch("app.eval.run_eval._traced_hybrid_search", side_effect=fake_search),
        patch("app.eval.run_eval.plan_task_node", fake_plan),
        patch("app.eval.run_eval.configure_langsmith_tracing", return_value=False),
    ):
        report = await evaluate(
            "00000000-0000-0000-0000-000000000001",
            dataset_path=dataset_file,
            top_k=5,
            output_path=out_file,
        )

    close_mock.assert_awaited_once()
    assert out_file.is_file()
    assert report["total_cases"] == 2
    assert report["succeeded_cases"] == 1
    assert report["summary"]["recall_at_k"] == 1.0
    assert report["summary"]["error_rate"] == 0.5
    assert report["models_seen"] == ["groq:test"]
    failed_case = next(c for c in report["cases"] if c["id"] == "fail-case")
    assert failed_case["status"] == "error"
    assert "ghp_secretvalue" not in failed_case["error"]
