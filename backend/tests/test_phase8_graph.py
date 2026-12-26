from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from pydantic import ValidationError

from app.api.runs import ApprovalDecisionRequest
from app.graph import main_graph, testing_subgraph


def test_patch_hash_changes_with_patch_content() -> None:
    h1 = testing_subgraph.compute_patch_hash("--- a/x.py\n+++ b/x.py\n-1\n+2")
    h2 = testing_subgraph.compute_patch_hash("--- a/x.py\n+++ b/x.py\n-1\n+3")
    assert h1 != h2
    assert len(h1) == 12


def test_compute_verification_status_distinguishes_all_outcomes() -> None:
    assert (
        testing_subgraph.compute_verification_status(
            requested=3, executed=0, failed=0, skipped=3, timed_out=False, infra_errors=0
        )
        == "not_run"
    )
    assert (
        testing_subgraph.compute_verification_status(
            requested=3, executed=3, failed=1, skipped=0, timed_out=False, infra_errors=0
        )
        == "failed"
    )
    assert (
        testing_subgraph.compute_verification_status(
            requested=3, executed=2, failed=0, skipped=1, timed_out=True, infra_errors=0
        )
        == "incomplete"
    )
    assert (
        testing_subgraph.compute_verification_status(
            requested=3, executed=2, failed=0, skipped=1, timed_out=False, infra_errors=1
        )
        == "incomplete"
    )
    assert (
        testing_subgraph.compute_verification_status(
            requested=3, executed=3, failed=0, skipped=0, timed_out=False, infra_errors=0
        )
        == "verified"
    )


def test_interpret_completed_job_separates_execution_from_test_outcome() -> None:
    ok, finding = testing_subgraph._interpret_completed_job(
        "job-1", "python_test", {"exit_code": 0, "passed": True}, iteration=1
    )
    assert ok is True
    assert finding is None

    ok_fail, fail_finding = testing_subgraph._interpret_completed_job(
        "job-2",
        "python_test",
        {"exit_code": 1, "passed": False, "stderr": "AssertionError: boom", "title": "test_x failed"},
        iteration=2,
    )
    assert ok_fail is False
    assert fail_finding is not None
    assert fail_finding["category"] == "verified_failure"
    assert fail_finding["source_tool"] == "pytest"
    assert fail_finding["evidence_verified"] is True
    assert fail_finding["iteration"] == 2


def test_approval_decision_request_validates_branch_and_title() -> None:
    ok = ApprovalDecisionRequest(decision="approve", branch_name="devpilot/fix-1", pr_title="Fix bug")
    assert ok.branch_name == "devpilot/fix-1"
    assert ok.pr_title == "Fix bug"

    for bad_branch in ("main", "master", "feat/../bad", "/leading", "trailing/", "   ", "bad.lock"):
        with pytest.raises(ValidationError):
            ApprovalDecisionRequest(decision="approve", branch_name=bad_branch)

    with pytest.raises(ValidationError):
        ApprovalDecisionRequest(decision="approve", pr_title="   ")


def test_route_after_tests_respects_max_iters_and_offline_and_timeout() -> None:
    assert (
        main_graph._route_after_tests(
            {"test_summary": {"executed": 2, "failed": 1, "iteration": 1, "timed_out": False}}
        )
        == "fix_generator_node"
    )
    assert (
        main_graph._route_after_tests(
            {"test_summary": {"executed": 2, "failed": 1, "iteration": 3, "timed_out": False}}
        )
        == "aggregate_report"
    )
    assert (
        main_graph._route_after_tests(
            {"test_summary": {"executed": 0, "failed": 0, "iteration": 1, "timed_out": False}}
        )
        == "aggregate_report"
    )
    assert (
        main_graph._route_after_tests(
            {"test_summary": {"executed": 1, "failed": 1, "iteration": 1, "timed_out": True}}
        )
        == "aggregate_report"
    )


class _FakeCursor:
    def __init__(self, row=None):
        self._row = row

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def execute(self, *args, **kwargs):
        return None

    async def fetchone(self):
        return self._row


class _FakeConn:
    def __init__(self, row=None):
        self._row = row

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    def cursor(self):
        return _FakeCursor(self._row)


class _FakePool:
    def __init__(self, row=None):
        self._row = row

    def connection(self):
        return _FakeConn(self._row)


@pytest.mark.asyncio
async def test_two_step_hitl_reject_confirm_pr_skips_documentation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    order: list[str] = []
    doc_called = False

    async def fake_plan(state):
        order.append("plan_task")
        return {"task_plan": [], "include_docs": True}

    async def fake_codebase(state):
        order.append("codebase")
        return {"retrieved_context_summary": "def f(): return 1"}

    async def fake_static(state):
        order.append("static_scan_job")
        return {"findings": [{"category": "static_finding", "source_tool": "ruff", "title": "unused"}]}

    async def fake_bug(state):
        order.append("bug_detection")
        return {"findings": [{"category": "llm_hypothesis", "source_tool": "bug_detection_agent", "title": "b"}]}

    async def fake_review(state):
        order.append("code_review")
        return {"findings": [{"category": "llm_hypothesis", "source_tool": "code_review_agent", "title": "r"}]}

    async def fake_fix(state):
        order.append("fix_generator")
        return {"proposed_patch_diff": "--- a/x.py\n+++ b/x.py\n-1\n+2", "proposed_patch_status": "patch_generated"}

    async def fake_test(state):
        order.append("testing_subgraph")
        return {
            "test_summary": {"executed": 2, "passed": 2, "failed": 0, "skipped": 0, "iteration": 1},
            "verification_status": "verified",
        }

    async def fake_doc(state):
        nonlocal doc_called
        doc_called = True
        return {"doc_patch_diff": "--- a/README.md\n+++ b/README.md\n+doc"}

    async def fake_agg(state):
        order.append("aggregate_report")
        return {"final_report": {"verification_status": "verified"}}

    monkeypatch.setattr(main_graph, "plan_task_node", fake_plan)
    monkeypatch.setattr(main_graph, "codebase_node", fake_codebase)
    monkeypatch.setattr(main_graph, "static_scan_job_node", fake_static)
    monkeypatch.setattr(main_graph, "bug_detection_node", fake_bug)
    monkeypatch.setattr(main_graph, "code_review_node", fake_review)
    monkeypatch.setattr(main_graph, "fix_generator_node", fake_fix)
    monkeypatch.setattr(main_graph, "build_testing_subgraph", lambda: fake_test)
    monkeypatch.setattr(main_graph, "documentation_node", fake_doc)
    monkeypatch.setattr(main_graph, "aggregate_report_node", fake_agg)
    monkeypatch.setattr(main_graph, "get_pool", lambda: _FakePool())

    graph = main_graph.build_main_graph(checkpointer=MemorySaver())
    cfg = {"configurable": {"thread_id": f"t-{uuid4()}"}}
    first = await graph.ainvoke(
        {
            "run_id": str(uuid4()),
            "user_id": str(uuid4()),
            "repo_id": str(uuid4()),
            "user_request": "Fix bug and update README",
            "include_docs": True,
        },
        config=cfg,
    )
    assert "__interrupt__" in first
    assert order.index("static_scan_job") < order.index("bug_detection")
    assert order.index("static_scan_job") < order.index("code_review")
    assert first["__interrupt__"][0].value["stage"] == "confirm_pr"

    second = await graph.ainvoke(Command(resume={"decision": "reject"}), config=cfg)
    assert doc_called is False
    assert second["doc_pr_consent"] == "rejected"


@pytest.mark.asyncio
async def test_two_step_hitl_approve_runs_docs_then_pr_approval(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    doc_called = False
    create_pr_mock = AsyncMock(return_value={"pr_url": "https://github.com/o/r/pull/1"})

    async def fake_noop(state):
        return {}

    async def fake_fix(state):
        return {"proposed_patch_diff": "--- a/x.py\n+++ b/x.py\n-1\n+2"}

    async def fake_test(state):
        return {
            "test_summary": {"executed": 1, "passed": 1, "failed": 0, "skipped": 0, "iteration": 1},
            "verification_status": "verified",
        }

    async def fake_doc(state):
        nonlocal doc_called
        doc_called = True
        return {"doc_patch_diff": "--- a/README.md\n+++ b/README.md\n+doc"}

    monkeypatch.setattr(main_graph, "plan_task_node", fake_noop)
    monkeypatch.setattr(main_graph, "codebase_node", fake_noop)
    monkeypatch.setattr(main_graph, "static_scan_job_node", fake_noop)
    monkeypatch.setattr(main_graph, "bug_detection_node", fake_noop)
    monkeypatch.setattr(main_graph, "code_review_node", fake_noop)
    monkeypatch.setattr(main_graph, "fix_generator_node", fake_fix)
    monkeypatch.setattr(main_graph, "build_testing_subgraph", lambda: fake_test)
    monkeypatch.setattr(main_graph, "documentation_node", fake_doc)
    monkeypatch.setattr(main_graph, "aggregate_report_node", fake_noop)
    monkeypatch.setattr(
        main_graph,
        "create_or_replace_pending_approval",
        AsyncMock(return_value={"changeset_sha256": "abc123"}),
    )
    monkeypatch.setattr(main_graph, "get_pool", lambda: _FakePool())
    monkeypatch.setattr(main_graph, "create_pr_node", create_pr_mock)

    graph = main_graph.build_main_graph(checkpointer=MemorySaver())
    cfg = {"configurable": {"thread_id": f"t-{uuid4()}"}}
    first = await graph.ainvoke(
        {
            "run_id": str(uuid4()),
            "user_id": str(uuid4()),
            "repo_id": str(uuid4()),
            "user_request": "Fix bug and update README",
            "include_docs": True,
        },
        config=cfg,
    )
    assert first["__interrupt__"][0].value["stage"] == "confirm_pr"

    second = await graph.ainvoke(Command(resume={"decision": "approve"}), config=cfg)
    assert doc_called is True
    assert second["__interrupt__"][0].value["stage"] == "pr_approval"
    assert "README.md" in second["__interrupt__"][0].value["diffs"]

    await graph.ainvoke(Command(resume={"decision": "approve"}), config=cfg)
    assert create_pr_mock.await_count == 1


@pytest.mark.asyncio
async def test_create_pr_node_returns_existing_pr_url_idempotently(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    row = (
        "running",
        "https://github.com/owner/repo/pull/42",
        str(uuid4()),
        "enc",
        12345,
        "owner/repo",
        "main",
        "consumed",
        "devpilot/run-12345678",
        "Title",
        "diff",
    )
    mcp_mock = AsyncMock()
    monkeypatch.setattr(main_graph, "get_pool", lambda: _FakePool(row=row))
    monkeypatch.setattr(main_graph, "create_branch_commit_and_pr", mcp_mock)

    res = await main_graph.create_pr_node({"run_id": str(uuid4()), "pr_approval_status": "approved"})
    assert res == {"pr_url": "https://github.com/owner/repo/pull/42"}
    assert mcp_mock.await_count == 0
