"""Regression tests for security hardening, rate limiting, exception sanitization, and archive fetch."""

from __future__ import annotations

import io
import tarfile
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.errors import AppError
from app.core.rate_limit import api_rate_limiter
from app.core.security import verify_runner_bearer
from app.main import _extract_client_ip, _match_rate_limit_rule, app
from app.mcp import github_read, github_write


def test_verify_runner_bearer_rejects_empty_config_token() -> None:
    with patch("app.core.security.settings") as mock_settings:
        mock_settings.runner_auth_token = ""
        assert verify_runner_bearer("Bearer ") is False
        assert verify_runner_bearer("Bearer anything") is False


def test_match_rate_limit_rule_covers_index_and_approval_routes() -> None:
    assert _match_rate_limit_rule("POST", "/api/repos/abc-123/index") == (
        "POST:/api/repos/{repo_id}/index",
        10,
        60.0,
    )
    assert _match_rate_limit_rule("POST", "/api/runs/run-456/approval") == (
        "POST:/api/runs/{run_id}/approval",
        20,
        60.0,
    )
    assert _match_rate_limit_rule("GET", "/api/runs/run-456") is None


def test_extract_client_ip_respects_proxy_flag() -> None:
    req = MagicMock()
    req.headers = {"x-forwarded-for": "198.51.100.99, 203.0.113.10, 10.0.0.1"}
    req.client.host = "10.0.0.1"

    with patch("app.main.settings") as mock_settings:
        mock_settings.trust_proxy_headers = False
        mock_settings.app_env = "development"
        mock_settings.trusted_proxy_hops = 1
        assert _extract_client_ip(req) == "10.0.0.1"

    with patch("app.main.settings") as mock_settings:
        mock_settings.trust_proxy_headers = True
        mock_settings.app_env = "development"
        mock_settings.trusted_proxy_hops = 1
        assert _extract_client_ip(req) == "10.0.0.1"

    with patch("app.main.settings") as mock_settings:
        mock_settings.trust_proxy_headers = True
        mock_settings.app_env = "development"
        mock_settings.trusted_proxy_hops = 2
        assert _extract_client_ip(req) == "203.0.113.10"


def test_rate_limit_blocks_excess_repo_index_requests() -> None:
    api_rate_limiter.reset()
    client = TestClient(app)
    for _ in range(10):
        resp = client.post("/api/repos/00000000-0000-0000-0000-000000000001/index")
        assert resp.status_code != 429
    resp = client.post("/api/repos/00000000-0000-0000-0000-000000000001/index")
    assert resp.status_code == 429
    api_rate_limiter.reset()


@pytest.mark.asyncio
async def test_github_write_sanitizes_internal_exception_message() -> None:
    secret_detail = "internal-db-host:5432 password=supersecret"
    with (
        patch("app.mcp.github_write.claim_approved_run_for_write", new=AsyncMock(return_value={"approval_id": "a1"})),
        patch("app.mcp.github_write._set_approval_status", new=AsyncMock()),
        patch("app.mcp.github_write.streamablehttp_client", side_effect=RuntimeError(secret_detail)),
        pytest.raises(AppError) as exc_info,
    ):
        await github_write.create_branch_commit_and_pr(
            run_id="00000000-0000-0000-0000-000000000001",
            user_id="00000000-0000-0000-0000-000000000002",
            token="ghp_test",
            full_name="owner/repo",
            base_branch="main",
            new_branch="devpilot/fix-1",
            pr_title="Fix",
            pr_body="Body",
            files_to_commit={"app/a.py": "x = 1\n"},
        )
    assert exc_info.value.code == "GITHUB_MCP_CONNECTION_ERROR"
    assert secret_detail not in exc_info.value.message


@pytest.mark.asyncio
async def test_get_repo_archive_files_filters_symlinks_and_tracks_truncation() -> None:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for name, data in [
            ("owner-repo-abc/app/ok1.py", b"print(1)\n"),
            ("owner-repo-abc/app/ok2.py", b"print(2)\n"),
            ("owner-repo-abc/app/ok3.py", b"print(3)\n"),
        ]:
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))

        sym = tarfile.TarInfo(name="owner-repo-abc/app/evil_link.py")
        sym.type = tarfile.SYMTYPE
        sym.linkname = "/etc/passwd"
        tf.addfile(sym)

    archive_bytes = buf.getvalue()

    class _FakeStreamResp:
        status_code = 200

        def __init__(self) -> None:
            self.headers: dict[str, str] = {}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def aiter_bytes(self):
            yield archive_bytes

    fake_client = MagicMock()
    fake_client.stream.return_value = _FakeStreamResp()

    files, truncated = await github_read.get_repo_archive_files(
        "ghp_test",
        "owner/repo",
        "abc123",
        max_files=2,
        client=fake_client,
    )
    assert truncated is True
    assert len(files) == 2
    assert "app/evil_link.py" not in files
    assert "app/ok1.py" in files
