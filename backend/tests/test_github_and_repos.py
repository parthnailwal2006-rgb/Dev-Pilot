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
    repo_uuid = uuid.uuid4()
    cur = AsyncMock()
    cur.fetchone = AsyncMock(return_value=(encrypt_token("gho_secret_token"),))
    cur.fetchall = AsyncMock(
        return_value=[(repo_uuid, "u/repo1", "main", "Python", "sha1", "indexed", 12)]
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
