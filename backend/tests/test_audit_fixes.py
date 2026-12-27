"""Regression / invariant tests for the full-codebase adversarial audit fixes."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, field_validator

from app.core.errors import register_exception_handlers
from app.core.security import cookie_kwargs, verify_runner_bearer
from app.gateway import gateway
from app.gateway.registry import ModelSpec
from app.mcp.github_read import _parse_next_link, get_file_content
from app.rag.chunker import MAX_CHUNK_CHARS, chunk_source, should_index_file
from app.ws.hub import ConnectionHub


def test_should_index_file_rejects_backslash_traversal_and_excluded_dirs() -> None:
    assert should_index_file("..\\secret.py", 10) is False
    assert should_index_file("node_modules\\index.js", 10) is False
    assert should_index_file("src/main.py", 10) is True


def test_chunk_source_caps_minified_single_line_file_to_max_chunk_chars() -> None:
    src = "const x = '" + ("a" * 20_000) + "';"
    chunks = chunk_source("app/minified.js", src)
    assert len(chunks) > 1
    assert all(len(c.content) <= MAX_CHUNK_CHARS for c in chunks)


def test_verify_runner_bearer_handles_non_ascii_without_raising() -> None:
    assert verify_runner_bearer("Bearer café") is False


def test_cookie_kwargs_production_case_insensitive() -> None:
    with patch("app.core.security.settings") as mock_settings:
        mock_settings.app_env = "Production"
        assert cookie_kwargs(60)["secure"] is True


def test_parse_next_link_rejects_untrusted_host() -> None:
    from app.core.errors import AppError

    with pytest.raises(AppError) as exc_info:
        _parse_next_link('<https://evil.example/next>; rel="next"')
    assert exc_info.value.code == "GITHUB_INVALID_RESPONSE"
    assert _parse_next_link('<https://api.github.com/user/repos?page=2>; rel="next"') == (
        "https://api.github.com/user/repos?page=2"
    )


@pytest.mark.asyncio
async def test_get_file_content_allows_valid_empty_file() -> None:
    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {"encoding": "base64", "content": "", "size": 0}
    with patch("app.mcp.github_read._github_get", new=AsyncMock(return_value=fake_resp)):
        text = await get_file_content("tok", "owner/repo", "pkg/__init__.py", "abc123")
    assert text == ""


def test_hub_clear_runner_returns_false_for_stale_socket() -> None:
    hub = ConnectionHub()
    ws_a = MagicMock()
    ws_b = MagicMock()
    hub.set_runner(ws_a, "r1")
    hub.set_runner(ws_b, "r1")
    assert hub.clear_runner(ws_a) is False
    assert hub.runner_socket is ws_b
    assert hub.clear_runner(ws_b) is True
    assert hub.runner_socket is None


@pytest.mark.asyncio
async def test_gateway_falls_back_on_single_model_404_non_retryable() -> None:
    spec1 = ModelSpec(
        provider="groq",
        model_id="deprecated-model",
        role_tier="reasoning",
        capabilities=frozenset(),
        account_group="groq",
        account_rpm_limit=30,
        model_rpm_limit=30,
        priority=1,
    )
    spec2 = ModelSpec(
        provider="nvidia",
        model_id="healthy-model",
        role_tier="reasoning",
        capabilities=frozenset(),
        account_group="nvidia",
        account_rpm_limit=30,
        model_rpm_limit=30,
        priority=2,
    )

    class _Err404(Exception):
        status_code = 404

    client1 = MagicMock()
    client1.ainvoke = AsyncMock(side_effect=_Err404("model not found"))
    client2 = MagicMock()
    ok_resp = MagicMock()
    ok_resp.usage_metadata = {"total_tokens": 12}
    client2.ainvoke = AsyncMock(return_value=ok_resp)

    def fake_build(spec, temperature=0.0):
        return client1 if spec.model_id == "deprecated-model" else client2

    with (
        patch.object(gateway, "select_candidates", return_value=[spec1, spec2]),
        patch.object(gateway, "_build_client", side_effect=fake_build),
        patch.object(gateway.rate_limiter, "is_daily_exhausted", new=AsyncMock(return_value=False)),
        patch.object(gateway.rate_limiter, "can_attempt", new=AsyncMock(return_value=True)),
        patch.object(gateway.rate_limiter, "record_usage", new=AsyncMock()),
    ):
        result, meta = await gateway.invoke_chat(["hi"], role_tier="reasoning")

    assert result is ok_resp
    assert meta["model"] == "healthy-model"


def test_validation_error_handler_sanitizes_non_serializable_ctx() -> None:
    from fastapi import FastAPI

    app = FastAPI()
    register_exception_handlers(app)

    class Body(BaseModel):
        x: int

        @field_validator("x")
        @classmethod
        def check_x(cls, v: int) -> int:
            if v < 0:
                raise ValueError("must be non-negative")
            return v

    @app.post("/t")
    def t(body: Body) -> dict:
        return {"x": body.x}

    client = TestClient(app)
    resp = client.post("/t", json={"x": -1})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


def test_mask_secrets_redacts_json_and_quoted_values_with_spaces() -> None:
    from app.core.logging_config import mask_secrets

    assert "super-secret-value" not in mask_secrets('{"api_key": "super-secret-value"}')
    assert "my secret pass" not in mask_secrets('password="my secret pass"')


@pytest.mark.asyncio
async def test_notify_runner_does_not_clear_replacement_socket() -> None:
    hub = ConnectionHub()
    ws1, ws2 = AsyncMock(), AsyncMock()

    async def fail_after_swap(_event: dict) -> None:
        hub.set_runner(ws2, "r1")
        raise RuntimeError("broken pipe")

    ws1.send_json.side_effect = fail_after_swap
    hub.set_runner(ws1, "r1")
    assert await hub.notify_runner({"type": "ping"}) is False
    assert hub.runner_socket is ws2


def test_apply_file_patch_pure_insertion_after_line_n() -> None:
    from app.mcp.patch_applier import apply_file_patch, parse_unified_diff

    patch = parse_unified_diff("--- a/f.py\n+++ b/f.py\n@@ -3,0 +4,1 @@\n+d\n")[0]
    assert apply_file_patch("a\nb\nc\n", patch) == "a\nb\nc\nd\n"


def test_chunk_source_preserves_top_level_code_alongside_symbols() -> None:
    src = "SECRET_FLAG = 'must_be_indexed'\n" * 5 + "\ndef helper():\n    return 1\n"
    chunks = chunk_source("app.py", src)
    assert any("SECRET_FLAG" in c.content for c in chunks)
    assert any(c.symbol_name == "helper" for c in chunks)


def test_interpret_completed_job_preserves_stdout_tail_when_stderr_present() -> None:
    from app.graph.testing_subgraph import _interpret_completed_job

    outcome, finding = _interpret_completed_job(
        "j1",
        "python_test",
        {
            "passed": False,
            "exit_code": 1,
            "stderr": "DeprecationWarning: foo",
            "stdout": "x" * 600 + "\nAssertionError: expected 42 got 0",
        },
        iteration=1,
    )
    assert outcome == "failed"
    assert finding is not None
    assert "AssertionError: expected 42 got 0" in finding["evidence"]


def test_bug_detection_sorts_static_findings_by_severity() -> None:
    from app.agents.bug_detection import _format_static_findings

    findings = [{"category": "static_finding", "severity": "low", "title": f"w{i}"} for i in range(10)]
    findings.append({"category": "static_finding", "severity": "critical", "title": "real_bug"})
    block, _ = _format_static_findings({"findings": findings})
    assert "real_bug" in block


def test_pack_context_chunks_accepts_structured_list_without_delimiter_split() -> None:
    from app.agents.context_packing import pack_context_chunks

    chunk = "def f():\n    '''\n\n---\n\nmore'''\n    return 1"
    packed, _, too_large = pack_context_chunks([chunk], max_chars=25, agent_name="Fix")
    assert too_large is True
    assert packed == ""


def test_devpilot_state_declares_gateway_meta() -> None:
    from app.graph.state import DevPilotState

    assert "gateway_meta" in DevPilotState.__annotations__


def test_default_runner_id_is_consistent() -> None:
    from app.api.runner import DEFAULT_RUNNER_ID

    assert DEFAULT_RUNNER_ID == "windows-local-1"


@pytest.mark.asyncio
async def test_gateway_excludes_non_retryable_and_surfaces_client_build_error() -> None:
    from app.core.errors import AppError

    spec_broken = ModelSpec(
        provider="openrouter",
        model_id="broken-dep",
        role_tier="reasoning",
        capabilities=frozenset(),
        account_group="openrouter_free",
        account_rpm_limit=20,
        model_rpm_limit=20,
        priority=1,
    )

    with (
        patch.object(gateway, "select_candidates", return_value=[spec_broken]),
        patch.object(
            gateway,
            "_build_client",
            side_effect=AppError("OPENROUTER_DEP_MISSING", "missing dep", 500),
        ),
        patch.object(gateway.rate_limiter, "is_daily_exhausted", new=AsyncMock(return_value=False)),
        patch.object(gateway.rate_limiter, "can_attempt", new=AsyncMock(return_value=True)),
        pytest.raises(AppError) as exc_info,
    ):
        await gateway.invoke_chat(["hi"], role_tier="reasoning")
    assert exc_info.value.code == "OPENROUTER_DEP_MISSING"
