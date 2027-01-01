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
    outcome, finding = testing_subgraph._interpret_completed_job(
        "job-1", "python_test", {"exit_code": 0, "passed": True}, iteration=1
    )
    assert outcome == "passed"
    assert finding is None

    # Fail-closed on missing or wrongly typed outcome fields
    for bad_payload in ({}, {"exit_code": "1"}, {"passed": "false"}):
        bad_outcome, bad_finding = testing_subgraph._interpret_completed_job(
            "job-bad", "python_test", bad_payload, iteration=1
        )
        assert bad_outcome == "invalid"
        assert bad_finding is None

    fail_outcome, fail_finding = testing_subgraph._interpret_completed_job(
        "job-2",
        "python_test",
        {"exit_code": 1, "passed": False, "stderr": "AssertionError: boom", "title": "test_x failed"},
        iteration=2,
    )
    assert fail_outcome == "failed"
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
            {
                "proposed_patch_status": "patch_generated",
                "proposed_patch_diff": "--- a/x.py\n+++ b/x.py\n@@ -1 +1 @@\n-1\n+2",
                "test_summary": {"executed": 2, "failed": 1, "iteration": 1, "timed_out": False},
            }
        )
        == "fix_generator_node"
    )
    assert (
        main_graph._route_after_tests(
            {
                "proposed_patch_status": "generation_failed",
                "proposed_patch_diff": "",
                "test_summary": {"executed": 2, "failed": 1, "iteration": 1, "timed_out": False},
            }
        )
        == "aggregate_report"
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
    monkeypatch.setattr(main_graph, "get_pool", lambda: _FakePool(row=("r1",)))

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
    monkeypatch.setattr(main_graph, "decrypt_token", lambda _enc: "ghp_test")
    monkeypatch.setattr(
        main_graph,
        "build_files_to_commit_from_diff",
        AsyncMock(return_value={"x.py": "2\n", "README.md": "doc\n"}),
    )
    approval_mock = AsyncMock(return_value={"changeset_sha256": "abc123"})
    monkeypatch.setattr(main_graph, "create_or_replace_pending_approval", approval_mock)
    monkeypatch.setattr(
        main_graph,
        "get_pool",
        lambda: _FakePool(row=("enc", "owner/repo", "main", "sha123456")),
    )
    monkeypatch.setattr(main_graph, "create_pr_node", create_pr_mock)

    graph = main_graph.build_main_graph(checkpointer=MemorySaver())
    cfg = {"configurable": {"thread_id": f"t-{uuid4()}"}}
    first = await graph.ainvoke(
        {
            "run_id": str(uuid4()),
            "user_id": str(uuid4()),
            "repo_id": str(uuid4()),
            "commit_sha": "sha123456",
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
    assert second["__interrupt__"][0].value["target_files"] == ["README.md", "x.py"]
    assert approval_mock.await_args.kwargs["files_to_commit"] == {"x.py": "2\n", "README.md": "doc\n"}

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
        "sha123456",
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


@pytest.mark.asyncio
async def test_fix_generator_prioritizes_newest_verified_failure_over_older_findings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.agents import fix_generator
    from app.agents.schemas import PatchOutput

    captured: dict = {}

    async def fake_invoke(messages, role_tier, schema):
        captured["human"] = messages[1].content
        return PatchOutput(unified_diff="", status="no_changes", summary=""), {}

    monkeypatch.setattr(fix_generator, "invoke_chat", fake_invoke)
    findings = [
        {"category": "llm_hypothesis", "severity": "low", "title": f"old-{i}", "source_tool": "bug_detection_agent"}
        for i in range(11)
    ]
    findings.append(
        {
            "category": "verified_failure",
            "severity": "high",
            "title": "pytest boom iter-2",
            "source_tool": "pytest",
            "iteration": 2,
        }
    )
    await fix_generator.fix_generator_node(
        {
            "user_request": "Fix test failure",
            "retrieved_context_summary": "def f(): return 1",
            "findings": findings,
        }
    )
    assert "pytest boom iter-2" in captured["human"]


@pytest.mark.asyncio
async def test_run_testing_cycle_propagates_cancelled_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        testing_subgraph,
        "_enqueue_and_poll_jobs",
        AsyncMock(
            return_value={
                "findings": [],
                "errors": [],
                "limitations": ["cancelled"],
                "executed": 0,
                "passed": 0,
                "failed": 0,
                "skipped": 2,
                "timed_out": False,
                "infra_errors": 0,
                "cancelled": True,
                "verification_status": "incomplete",
            }
        ),
    )
    out = await testing_subgraph.run_testing_cycle(
        {"run_id": str(uuid4()), "proposed_patch_diff": "--- a/x.py\n+++ b/x.py\n-1\n+2"}
    )
    assert out["cancelled"] is True
    assert main_graph._route_approval(out) == main_graph.END


@pytest.mark.asyncio
async def test_enqueue_and_poll_cancels_pending_jobs_when_runner_offline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    executed_sql: list[str] = []
    job_id = str(uuid4())

    class _TrackingCursor:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def execute(self, sql, *args, **kwargs):
            executed_sql.append(sql)

        async def fetchone(self):
            return ("run-1",)

        async def fetchall(self):
            return [(job_id,)]

    class _TrackingConn:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        def transaction(self):
            return self

        def cursor(self):
            return _TrackingCursor()

    class _TrackingPool:
        def connection(self):
            return _TrackingConn()

    monkeypatch.setattr(testing_subgraph, "get_pool", lambda: _TrackingPool())
    monkeypatch.setattr(testing_subgraph.hub, "notify_runner", AsyncMock(return_value=False))

    out = await testing_subgraph._enqueue_and_poll_jobs(
        state={"run_id": str(uuid4())},
        job_types=["python_static"],
        key_prefix="pre-scan",
        patch_diff="",
        iteration=0,
    )
    assert out["verification_status"] == "not_run"
    assert any("SET status = 'cancelled'" in sql for sql in executed_sql)


@pytest.mark.asyncio
async def test_decide_approval_confirm_pr_rejects_concurrent_duplicate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from fastapi import BackgroundTasks

    from app.api import runs
    from app.core.errors import AppError

    class _SeqCursor:
        def __init__(self, rows):
            self._rows = rows

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def execute(self, *args, **kwargs):
            return None

        async def fetchone(self):
            return self._rows.pop(0) if self._rows else None

    class _SeqConn:
        def __init__(self, rows):
            self._rows = rows

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        def cursor(self):
            return _SeqCursor(self._rows)

    class _SeqPool:
        def __init__(self):
            self.rows = [("thread-1", "awaiting_doc_consent", None, "main"), None]

        def connection(self):
            return _SeqConn(self.rows)

    pool = _SeqPool()
    monkeypatch.setattr(runs, "get_pool", lambda: pool)
    bg = BackgroundTasks()
    with pytest.raises(AppError) as exc_info:
        await runs.decide_approval(
            run_id=uuid4(),
            body=ApprovalDecisionRequest(decision="approve", stage="confirm_pr"),
            background_tasks=bg,
            session={"user_id": str(uuid4())},
        )
    assert exc_info.value.code == "INVALID_STAGE"
    assert exc_info.value.status_code == 409
    assert len(bg.tasks) == 0


@pytest.mark.asyncio
async def test_execute_run_marks_whitespace_only_patch_completed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from contextlib import asynccontextmanager

    from app.api import runs

    executed_sql: list[str] = []

    class _FakeGraph:
        async def astream(self, *args, **kwargs):
            yield {"aggregate_report": {"proposed_patch_diff": "   \n  ", "final_report": None}}

    @asynccontextmanager
    async def fake_lock(_tid):
        yield

    class _SqlCursor:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def execute(self, sql, *args, **kwargs):
            executed_sql.append(sql)

        async def fetchone(self):
            return ("run-1",)

    class _SqlConn:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        def cursor(self):
            return _SqlCursor()

    class _SqlPool:
        def connection(self):
            return _SqlConn()

    monkeypatch.setattr(runs, "acquire_thread_lock", fake_lock)
    monkeypatch.setattr(runs, "get_compiled_graph", lambda: _FakeGraph())
    monkeypatch.setattr(runs, "get_pool", lambda: _SqlPool())

    await runs._execute_run({"run_id": str(uuid4()), "user_id": str(uuid4())}, "thread-1")
    assert any("SET status = 'completed'" in sql for sql in executed_sql)


@pytest.mark.asyncio
async def test_resume_run_marks_failed_when_create_pr_returns_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from contextlib import asynccontextmanager

    from app.api import runs

    class _FakeGraph:
        async def astream(self, *args, **kwargs):
            yield {"create_pr": {"errors": [{"code": "EMPTY_PATCH", "message": "No patch diff to commit."}]}}

    @asynccontextmanager
    async def fake_lock(_tid):
        yield

    mark_failed = AsyncMock()
    monkeypatch.setattr(runs, "acquire_thread_lock", fake_lock)
    monkeypatch.setattr(runs, "get_compiled_graph", lambda: _FakeGraph())
    monkeypatch.setattr(runs, "_mark_run_failed", mark_failed)

    await runs._resume_run(str(uuid4()), "thread-1", "approve", user_id=str(uuid4()))
    assert mark_failed.await_count == 1
    assert mark_failed.await_args.args[1] == "EMPTY_PATCH"


@pytest.mark.asyncio
async def test_cancelled_run_short_circuits_after_static_scan_and_in_agents(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.agents import bug_detection, code_review, fix_generator

    assert main_graph._route_after_static_scan({"cancelled": True}) == main_graph.END
    assert main_graph._route_after_static_scan({"cancelled": False}) == [
        "bug_detection_node",
        "code_review_node",
    ]

    invoke_spy = AsyncMock()
    monkeypatch.setattr(bug_detection, "invoke_chat", invoke_spy)
    monkeypatch.setattr(code_review, "invoke_chat", invoke_spy)
    monkeypatch.setattr(fix_generator, "invoke_chat", invoke_spy)

    state = {"cancelled": True, "retrieved_context_summary": "def f(): return 1", "findings": []}
    assert await bug_detection.bug_detection_node(state) == {}
    assert await code_review.code_review_node(state) == {}
    assert await fix_generator.fix_generator_node(state) == {}
    assert invoke_spy.await_count == 0


def test_route_after_confirm_pr_supports_code_only_skip_docs() -> None:
    assert main_graph._route_after_confirm_pr({"doc_pr_consent": "rejected", "include_docs": True}) == main_graph.END
    assert main_graph._route_after_confirm_pr({"doc_pr_consent": "approved", "include_docs": True}) == "documentation_node"
    assert main_graph._route_after_confirm_pr({"doc_pr_consent": "approved", "include_docs": False}) == "human_approval"
    assert main_graph._route_after_confirm_pr({"doc_pr_consent": "approved"}) == "documentation_node"
