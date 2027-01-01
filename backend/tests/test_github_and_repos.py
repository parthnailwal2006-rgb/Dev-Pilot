import base64
import uuid
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.errors import AppError
from app.core.security import SESSION_COOKIE_NAME, encrypt_token, sign_payload
from app.main import app
from app.mcp.github_read import (
    get_branch_head_sha,
    get_file_content,
    get_repo_tree,
    list_user_repos,
)


def _auth_cookie() -> str:
    return sign_payload({"user_id": str(uuid.uuid4()), "github_user_id": settings.allowed_github_user_id})


def _mock_response(status_code: int, json_data=None, headers=None) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.headers = headers or {}
    resp.json.return_value = json_data
    return resp


@pytest.mark.asyncio
async def test_list_user_repos_follows_pagination():
    page1 = _mock_response(
        200,
        [{"id": 1, "full_name": "u/repo1", "default_branch": "main", "language": "Python"}],
        headers={"Link": '<https://api.github.com/user/repos?page=2>; rel="next"'},
    )
    page2 = _mock_response(
        200,
        [{"id": 2, "full_name": "u/repo2", "default_branch": "dev", "language": "TypeScript"}],
        headers={},
    )
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=[page1, page2])

    repos = await list_user_repos("gho_tok", client=mock_client)
    assert len(repos) == 2
    assert [r["full_name"] for r in repos] == ["u/repo1", "u/repo2"]


@pytest.mark.asyncio
async def test_get_branch_head_sha_retries_transient_503_and_maps_401():
    transient = _mock_response(503)
    ok = _mock_response(200, {"object": {"sha": "abc123"}})
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=[transient, ok])

    with patch("app.mcp.github_read.asyncio.sleep", AsyncMock()):
        sha = await get_branch_head_sha("gho_tok", "u/repo", "main", client=mock_client)
    assert sha == "abc123"

    unauth_client = AsyncMock()
    unauth_client.get = AsyncMock(return_value=_mock_response(401))
    with pytest.raises(AppError) as exc_info:
        await get_branch_head_sha("bad_tok", "u/repo", "main", client=unauth_client)
    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "GITHUB_UNAUTHORIZED"


@pytest.mark.asyncio
async def test_get_branch_head_sha_timeout_maps_to_504():
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=httpx.TimeoutException("timed out"))

    with patch("app.mcp.github_read.asyncio.sleep", AsyncMock()), pytest.raises(AppError) as exc_info:
        await get_branch_head_sha("tok", "u/repo", "main", client=mock_client)
    assert exc_info.value.status_code == 504
    assert exc_info.value.code == "GITHUB_TIMEOUT"


@pytest.mark.asyncio
async def test_get_repo_tree_preserves_truncated_flag():
    resp = _mock_response(
        200,
        {"truncated": True, "tree": [{"path": "app.py", "type": "blob", "mode": "100644", "size": 10}]},
    )
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=resp)

    tree = await get_repo_tree("tok", "u/repo", "sha1", client=mock_client)
    assert tree.truncated is True
    assert len(tree.tree) == 1


@pytest.mark.asyncio
async def test_get_file_content_strict_utf8_and_encoding_check():
    bad_utf8 = base64.b64encode(b"\xff\xfe\x00invalid").decode("ascii")
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=_mock_response(200, {"encoding": "base64", "content": bad_utf8}))

    with pytest.raises(AppError) as exc_info:
        await get_file_content("tok", "u/repo", "bad.py", "sha1", client=mock_client)
    assert exc_info.value.code == "GITHUB_INVALID_ENCODING"

    mock_client.get = AsyncMock(return_value=_mock_response(200, {"encoding": "none", "content": ""}))
    with pytest.raises(AppError) as exc_info2:
        await get_file_content("tok", "u/repo", "huge.py", "sha1", client=mock_client)
    assert exc_info2.value.code == "GITHUB_FILE_UNSUPPORTED"


def test_get_repos_endpoint_syncs_and_returns_chunk_count():
    from datetime import UTC, datetime

    repo_uuid = uuid.uuid4()
    updated_at = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    cur = AsyncMock()
    cur.fetchone = AsyncMock(return_value=(encrypt_token("gho_secret_token"),))
    cur.fetchall = AsyncMock(
        return_value=[(repo_uuid, "u/repo1", "main", "Python", "sha1", "indexed", 12, updated_at, False)]
    )
    cur.execute = AsyncMock()
    cur.executemany = AsyncMock()

    @asynccontextmanager
    async def _cursor():
        yield cur

    @asynccontextmanager
    async def _transaction():
        yield

    conn = MagicMock()
    conn.cursor = _cursor
    conn.transaction = _transaction

    @asynccontextmanager
    async def _connection():
        yield conn

    pool = MagicMock()
    pool.connection = _connection

    client = TestClient(app)
    client.cookies.set(SESSION_COOKIE_NAME, _auth_cookie())

    with (
        patch("app.api.repos.get_pool", return_value=pool),
        patch(
            "app.api.repos.list_user_repos",
            AsyncMock(return_value=[{"id": 101, "full_name": "u/repo1", "default_branch": "main", "language": "Python"}]),
        ),
    ):
        resp = client.get("/api/repos")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data["repos"]) == 1
    assert data["repos"][0]["chunk_count"] == 12
    assert data["repos"][0]["index_status"] == "indexed"
    assert data["repos"][0]["updated_at"] == updated_at.isoformat()
    assert data["repos"][0]["is_stale_indexing"] is False


def test_get_repo_index_status_is_db_only_and_reports_stale_flag():
    from datetime import UTC, datetime

    repo_uuid = uuid.uuid4()
    updated_at = datetime(2026, 1, 1, 10, 0, tzinfo=UTC)
    cur = AsyncMock()
    cur.fetchone = AsyncMock(
        side_effect=[
            (repo_uuid, "abcdef1234567", "indexing", updated_at, True, 42),
            None,
        ]
    )
    cur.execute = AsyncMock()

    @asynccontextmanager
    async def _cursor():
        yield cur

    conn = MagicMock()
    conn.cursor = _cursor

    @asynccontextmanager
    async def _connection():
        yield conn

    pool = MagicMock()
    pool.connection = _connection

    client = TestClient(app)
    client.cookies.set(SESSION_COOKIE_NAME, _auth_cookie())

    with (
        patch("app.api.repos.get_pool", return_value=pool),
        patch("app.api.repos.list_user_repos", AsyncMock(side_effect=AssertionError("Must not call GitHub"))),
    ):
        ok_resp = client.get(f"/api/repos/{repo_uuid}/status")
        missing_resp = client.get(f"/api/repos/{uuid.uuid4()}/status")
        bad_resp = client.get("/api/repos/not-a-uuid/status")

    assert ok_resp.status_code == 200
    assert ok_resp.json() == {
        "repo_id": str(repo_uuid),
        "last_indexed_sha": "abcdef1234567",
        "index_status": "indexing",
        "updated_at": updated_at.isoformat(),
        "is_stale_indexing": True,
        "chunk_count": 42,
    }
    assert missing_resp.status_code == 404
    assert missing_resp.json()["error"]["code"] == "REPO_NOT_FOUND"
    assert bad_resp.status_code == 422


def test_trigger_index_returns_202_and_409_on_conflict():
    from datetime import UTC, datetime

    repo_uuid = uuid.uuid4()
    cur = AsyncMock()
    cur.fetchone = AsyncMock(
        side_effect=[("u/repo1", "main", datetime(2026, 1, 1, tzinfo=UTC)), None, ("indexing",)]
    )
    cur.execute = AsyncMock()

    @asynccontextmanager
    async def _cursor():
        yield cur

    conn = MagicMock()
    conn.cursor = _cursor

    @asynccontextmanager
    async def _connection():
        yield conn

    pool = MagicMock()
    pool.connection = _connection

    client = TestClient(app)
    client.cookies.set(SESSION_COOKIE_NAME, _auth_cookie())

    with (
        patch("app.api.repos.get_pool", return_value=pool),
        patch("app.api.repos._run_indexing_job", AsyncMock()),
    ):
        resp1 = client.post(f"/api/repos/{repo_uuid}/index")
        resp2 = client.post(f"/api/repos/{repo_uuid}/index")

    assert resp1.status_code == 202
    assert resp1.json()["status"] == "indexing"
    assert resp1.json()["is_stale_indexing"] is False
    assert resp1.json()["updated_at"] is not None
    assert resp2.status_code == 409
    assert resp2.json()["error"]["code"] == "INDEXING_IN_PROGRESS"

    bad_uuid_resp = client.post("/api/repos/not-a-uuid/index")
    assert bad_uuid_resp.status_code == 422


@pytest.mark.asyncio
async def test_github_read_rejects_repo_and_path_traversal_before_http_call() -> None:
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=AssertionError("HTTP call must not be made on invalid paths"))

    for bad_repo in ("owner/repo/../../orgs/victim", "../victim/repo", "noslash", "a/b c"):
        with pytest.raises(AppError) as exc:
            await get_branch_head_sha("tok", bad_repo, "main", client=mock_client)
        assert exc.value.code == "INVALID_REPO"
        assert exc.value.status_code == 400

    for bad_path in ("../../orgs/victim/repos", "/etc/passwd", "a\\b.py", "a//b.py", "a/./b.py", ""):
        with pytest.raises(AppError) as exc:
            await get_file_content("tok", "owner/repo", bad_path, "main", client=mock_client)
        assert exc.value.code == "INVALID_FILE_PATH"
        assert exc.value.status_code == 400

    mock_client.get.assert_not_called()


@pytest.mark.asyncio
async def test_run_indexing_job_skips_when_commit_sha_and_model_unchanged() -> None:
    from datetime import UTC, datetime

    from app.api.repos import _run_indexing_job

    claim_ts = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    repo_uuid = str(uuid.uuid4())
    gen_uuid = str(uuid.uuid4())

    cur = AsyncMock()
    cur.fetchone = AsyncMock(return_value=("abc1234567", gen_uuid, False))
    cur.execute = AsyncMock()

    @asynccontextmanager
    async def _cursor():
        yield cur

    conn = MagicMock()
    conn.cursor = _cursor

    @asynccontextmanager
    async def _connection():
        yield conn

    pool = MagicMock()
    pool.connection = _connection

    tree_mock = AsyncMock(side_effect=AssertionError("Must not fetch tree when unchanged"))
    file_mock = AsyncMock(side_effect=AssertionError("Must not fetch files when unchanged"))
    index_mock = AsyncMock(side_effect=AssertionError("Must not write chunks when unchanged"))

    with (
        patch("app.api.repos._get_github_token", AsyncMock(return_value="gho_tok")),
        patch("app.api.repos.get_branch_head_sha", AsyncMock(return_value="abc1234567")),
        patch("app.api.repos.get_repo_tree", tree_mock),
        patch("app.api.repos.get_file_content", file_mock),
        patch("app.api.repos.index_chunks", index_mock),
        patch("app.api.repos.get_pool", return_value=pool),
    ):
        await _run_indexing_job("user-1", repo_uuid, "owner/repo", "main", claim_ts=claim_ts, force=False)

    tree_mock.assert_not_called()
    file_mock.assert_not_called()
    index_mock.assert_not_called()
    # Second SQL call must restore index_status='indexed' guarded by claim_ts.
    update_sql, update_params = cur.execute.await_args_list[-1].args
    assert "index_status = 'indexed'" in update_sql
    assert "updated_at = %s" in update_sql
    assert update_params == (repo_uuid, claim_ts)


@pytest.mark.asyncio
async def test_can_skip_unchanged_index_rejects_stale_model_or_missing_generation() -> None:
    from app.api.repos import _can_skip_unchanged_index

    gen_uuid = str(uuid.uuid4())
    cur = AsyncMock()
    cur.fetchone = AsyncMock(
        side_effect=[
            ("abc123", None, False),      # Missing active_generation_id
            ("abc123", gen_uuid, True),   # Embedding model mismatch / NULL embedding
            ("other", gen_uuid, False),   # Different commit SHA
            ("abc123", gen_uuid, False),  # Safe to skip
        ]
    )
    cur.execute = AsyncMock()

    @asynccontextmanager
    async def _cursor():
        yield cur

    conn = MagicMock()
    conn.cursor = _cursor

    @asynccontextmanager
    async def _connection():
        yield conn

    pool = MagicMock()
    pool.connection = _connection

    with patch("app.api.repos.get_pool", return_value=pool):
        assert await _can_skip_unchanged_index("repo-1", "abc123") is False
        assert await _can_skip_unchanged_index("repo-1", "abc123") is False
        assert await _can_skip_unchanged_index("repo-1", "abc123") is False
        assert await _can_skip_unchanged_index("repo-1", "abc123") is True


@pytest.mark.asyncio
async def test_run_indexing_job_force_bypasses_unchanged_skip() -> None:
    from app.api.repos import _run_indexing_job

    cur = AsyncMock()
    cur.execute = AsyncMock()

    @asynccontextmanager
    async def _cursor():
        yield cur

    conn = MagicMock()
    conn.cursor = _cursor

    @asynccontextmanager
    async def _connection():
        yield conn

    pool = MagicMock()
    pool.connection = _connection

    skip_mock = AsyncMock(side_effect=AssertionError("force=True must bypass fast-path skip"))
    empty_tree = MagicMock(truncated=False, tree=[])
    index_mock = AsyncMock(return_value={"total": 0, "embedded": 0, "reused": 0})

    with (
        patch("app.api.repos._get_github_token", AsyncMock(return_value="gho_tok")),
        patch("app.api.repos.get_branch_head_sha", AsyncMock(return_value="abc1234567")),
        patch("app.api.repos._can_skip_unchanged_index", skip_mock),
        patch("app.api.repos.get_repo_tree", AsyncMock(return_value=empty_tree)),
        patch("app.api.repos.index_chunks", index_mock),
        patch("app.api.repos.get_pool", return_value=pool),
    ):
        await _run_indexing_job("user-1", "repo-1", "owner/repo", "main", claim_ts=None, force=True)

    skip_mock.assert_not_called()
    index_mock.assert_awaited_once()
    update_sql = cur.execute.await_args_list[-1].args[0]
    assert "index_status = 'indexed'" in update_sql
