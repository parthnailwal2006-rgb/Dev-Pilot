from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.core.errors import AppError
from app.graph import main_graph
from app.mcp import patch_applier


def test_parse_and_apply_single_file_modification() -> None:
    original = "def login(user):\n    if user == None:\n        return False\n    return True\n"
    diff = (
        "--- a/app/auth.py\n"
        "+++ b/app/auth.py\n"
        "@@ -1,4 +1,4 @@\n"
        " def login(user):\n"
        "-    if user == None:\n"
        "+    if user is None:\n"
        "         return False\n"
        "     return True\n"
    )
    patches = patch_applier.parse_unified_diff(diff)
    assert len(patches) == 1
    assert patches[0].file_path == "app/auth.py"
    assert patches[0].is_new_file is False

    updated = patch_applier.apply_file_patch(original, patches[0])
    assert updated == "def login(user):\n    if user is None:\n        return False\n    return True\n"


def test_apply_preserves_crlf_line_endings() -> None:
    original = "a = 1\r\nb = 2\r\nc = 3\r\n"
    diff = "--- a/x.py\n+++ b/x.py\n@@ -1,3 +1,3 @@\n a = 1\n-b = 2\n+b = 20\n c = 3\n"
    patch = patch_applier.parse_unified_diff(diff)[0]
    assert patch_applier.apply_file_patch(original, patch) == "a = 1\r\nb = 20\r\nc = 3\r\n"


def test_parse_and_apply_new_file() -> None:
    diff = (
        "--- /dev/null\n"
        "+++ b/docs/notes.md\n"
        "@@ -0,0 +1,2 @@\n"
        "+# Notes\n"
        "+Hello\n"
    )
    patch = patch_applier.parse_unified_diff(diff)[0]
    assert patch.is_new_file is True
    assert patch_applier.apply_file_patch("", patch) == "# Notes\nHello\n"


def test_apply_multi_hunk_same_file() -> None:
    original = "l1\nl2\nl3\nl4\nl5\nl6\n"
    diff = (
        "--- a/m.py\n"
        "+++ b/m.py\n"
        "@@ -1,2 +1,2 @@\n"
        "-l1\n"
        "+L1\n"
        " l2\n"
        "@@ -5,2 +5,2 @@\n"
        " l5\n"
        "-l6\n"
        "+L6\n"
    )
    patch = patch_applier.parse_unified_diff(diff)[0]
    assert patch_applier.apply_file_patch(original, patch) == "L1\nl2\nl3\nl4\nl5\nL6\n"


@pytest.mark.parametrize(
    "bad_diff,expected_code",
    [
        ("", "EMPTY_PATCH"),
        ("--- a/x.py\n+++ /dev/null\n@@ -1,1 +0,0 @@\n-a\n", "UNSUPPORTED_PATCH"),
        ("--- a/old.py\n+++ b/new.py\n@@ -1,1 +1,1 @@\n-a\n+b\n", "UNSUPPORTED_PATCH"),
        ("GIT binary patch\nliteral 0\n", "UNSUPPORTED_PATCH"),
        ("--- a/../secret.py\n+++ b/../secret.py\n@@ -1,1 +1,1 @@\n-a\n+b\n", "INVALID_FILE_PATH"),
        (
            (
                "--- a/x.py\n+++ b/x.py\n@@ -1,1 +1,1 @@\n-a\n+b\n"
                "--- a/x.py\n+++ b/x.py\n@@ -1,1 +1,1 @@\n-b\n+c\n"
            ),
            "PATCH_APPLY_FAILED",
        ),
        ("--- a/x.py\n+++ b/x.py\n@@ -1,2 +1,2 @@\n-a\n+b\n", "PATCH_APPLY_FAILED"),
    ],
)
def test_parse_unified_diff_rejects_unsafe_or_malformed_diffs(bad_diff: str, expected_code: str) -> None:
    with pytest.raises(AppError) as exc_info:
        patch_applier.parse_unified_diff(bad_diff)
    assert exc_info.value.code == expected_code


def test_apply_rejects_context_and_deletion_mismatch() -> None:
    diff_ctx = "--- a/x.py\n+++ b/x.py\n@@ -1,2 +1,2 @@\n wrong\n-b\n+B\n"
    patch_ctx = patch_applier.parse_unified_diff(diff_ctx)[0]
    with pytest.raises(AppError) as exc_info:
        patch_applier.apply_file_patch("a\nb\n", patch_ctx)
    assert exc_info.value.code == "PATCH_APPLY_FAILED"

    diff_del = "--- a/x.py\n+++ b/x.py\n@@ -1,1 +1,1 @@\n-wrong\n+B\n"
    patch_del = patch_applier.parse_unified_diff(diff_del)[0]
    with pytest.raises(AppError) as exc_info2:
        patch_applier.apply_file_patch("actual\n", patch_del)
    assert exc_info2.value.code == "PATCH_APPLY_FAILED"


def test_apply_realigns_only_unique_verbatim_hunk_match() -> None:
    original = "h1\nh2\nh3\nh4\nold_val = 1\nh6\n"
    drifted = "--- a/x.py\n+++ b/x.py\n@@ -2,3 +2,3 @@\n h4\n-old_val = 1\n+old_val = 2\n h6\n"
    patch = patch_applier.parse_unified_diff(drifted)[0]
    assert patch_applier.apply_file_patch(original, patch) == "h1\nh2\nh3\nh4\nold_val = 2\nh6\n"

    # Ambiguous duplicate block MUST fail closed
    dup_original = "x = 1\ny = 2\nx = 1\ny = 2\n"
    ambiguous = "--- a/x.py\n+++ b/x.py\n@@ -2,1 +2,1 @@\n-x = 1\n+x = 9\n"
    amb_patch = patch_applier.parse_unified_diff(ambiguous)[0]
    with pytest.raises(AppError) as exc_info:
        patch_applier.apply_file_patch(dup_original, amb_patch)
    assert exc_info.value.code == "PATCH_APPLY_FAILED"


@pytest.mark.asyncio
async def test_build_files_rejects_missing_or_stale_commit_sha(monkeypatch: pytest.MonkeyPatch) -> None:
    diff = "--- a/x.py\n+++ b/x.py\n@@ -1,1 +1,1 @@\n-a\n+b\n"

    with pytest.raises(AppError) as missing_exc:
        await patch_applier.build_files_to_commit_from_diff(
            diff_text=diff,
            token="ghp_test",
            full_name="owner/repo",
            default_branch="main",
            expected_commit_sha="",
        )
    assert missing_exc.value.code == "MISSING_BASE_COMMIT"

    monkeypatch.setattr(patch_applier, "get_branch_head_sha", AsyncMock(return_value="def456"))
    get_file_mock = AsyncMock()
    monkeypatch.setattr(patch_applier, "get_file_content", get_file_mock)

    with pytest.raises(AppError) as stale_exc:
        await patch_applier.build_files_to_commit_from_diff(
            diff_text=diff,
            token="ghp_test",
            full_name="owner/repo",
            default_branch="main",
            expected_commit_sha="abc123",
        )
    assert stale_exc.value.code == "STALE_BASE_COMMIT"
    assert stale_exc.value.status_code == 409
    assert get_file_mock.await_count == 0


@pytest.mark.asyncio
async def test_build_files_pins_fetch_to_expected_commit_sha(monkeypatch: pytest.MonkeyPatch) -> None:
    diff = "--- a/app/x.py\n+++ b/app/x.py\n@@ -1,1 +1,1 @@\n-old\n+new\n"
    monkeypatch.setattr(patch_applier, "get_branch_head_sha", AsyncMock(return_value="abc123"))
    get_file_mock = AsyncMock(return_value="old\n")
    monkeypatch.setattr(patch_applier, "get_file_content", get_file_mock)

    files = await patch_applier.build_files_to_commit_from_diff(
        diff_text=diff,
        token="ghp_test",
        full_name="owner/repo",
        default_branch="main",
        expected_commit_sha="abc123",
    )
    assert files == {"app/x.py": "new\n"}
    assert get_file_mock.await_args.kwargs["ref"] == "abc123"


@pytest.mark.asyncio
async def test_human_approval_node_fails_cleanly_on_stale_commit(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Cursor:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def execute(self, *args, **kwargs):
            return None

        async def fetchone(self):
            return ("enc", "owner/repo", "main", "abc123")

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

    monkeypatch.setattr(main_graph, "get_pool", lambda: _Pool())
    monkeypatch.setattr(main_graph, "decrypt_token", lambda _enc: "ghp_test")
    monkeypatch.setattr(
        main_graph,
        "build_files_to_commit_from_diff",
        AsyncMock(side_effect=AppError("STALE_BASE_COMMIT", "main moved", 409)),
    )
    approval_mock = AsyncMock()
    monkeypatch.setattr(main_graph, "create_or_replace_pending_approval", approval_mock)

    out = await main_graph.human_approval_node(
        {
            "run_id": str(uuid4()),
            "user_id": str(uuid4()),
            "commit_sha": "abc123",
            "user_request": "Fix bug",
            "proposed_patch_diff": "--- a/x.py\n+++ b/x.py\n@@ -1,1 +1,1 @@\n-a\n+b\n",
        }
    )
    assert out["pr_approval_status"] == "not_requested"
    assert out["errors"][0]["code"] == "STALE_BASE_COMMIT"
    assert approval_mock.await_count == 0


@pytest.mark.asyncio
async def test_create_pr_node_pushes_real_updated_files(monkeypatch: pytest.MonkeyPatch) -> None:
    row = (
        "running",
        None,
        str(uuid4()),
        "enc",
        12345,
        "owner/repo",
        "main",
        "abc123",
        "approved",
        "devpilot/run-12345678",
        "Fix bug",
        "--- a/app/x.py\n+++ b/app/x.py\n@@ -1,1 +1,1 @@\n-old\n+new\n",
    )

    class _Cursor:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def execute(self, *args, **kwargs):
            return None

        async def fetchone(self):
            return row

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

    mcp_mock = AsyncMock(return_value="https://github.com/owner/repo/pull/99")
    monkeypatch.setattr(main_graph, "get_pool", lambda: _Pool())
    monkeypatch.setattr(main_graph, "decrypt_token", lambda _enc: "ghp_test")
    monkeypatch.setattr(
        main_graph,
        "build_files_to_commit_from_diff",
        AsyncMock(return_value={"app/x.py": "new\n"}),
    )
    monkeypatch.setattr(main_graph, "create_branch_commit_and_pr", mcp_mock)

    out = await main_graph.create_pr_node(
        {"run_id": str(uuid4()), "commit_sha": "abc123", "pr_approval_status": "approved"}
    )
    assert out == {"pr_url": "https://github.com/owner/repo/pull/99"}
    assert mcp_mock.await_args.kwargs["files_to_commit"] == {"app/x.py": "new\n"}


def test_apply_adds_trailing_newline_when_patch_transitions_from_no_eof_nl() -> None:
    """Invariant: patch removing '\\ No newline at end of file' must add the trailing newline."""
    original = "line1"
    diff = (
        "--- a/f.py\n"
        "+++ b/f.py\n"
        "@@ -1,1 +1,1 @@\n"
        "-line1\n"
        "\\ No newline at end of file\n"
        "+line1\n"
    )
    patch = patch_applier.parse_unified_diff(diff)[0]
    assert patch.hunks[0].old_has_trailing_newline is False
    assert patch.hunks[0].new_has_trailing_newline is True
    assert patch_applier.apply_file_patch(original, patch) == "line1\n"


def test_parse_rejects_blank_line_inside_new_file_hunk() -> None:
    """Invariant: new-file hunks must not silently coerce blank lines into context lines."""
    diff = "--- /dev/null\n+++ b/new.py\n@@ -0,1 +1,2 @@\n+line1\n\n"
    with pytest.raises(AppError) as exc_info:
        patch_applier.parse_unified_diff(diff)
    assert exc_info.value.code == "PATCH_APPLY_FAILED"


def test_apply_rejects_zero_old_start_with_nonzero_old_count() -> None:
    """Invariant: unified diff hunk old_start=0 is only valid when old_count=0."""
    diff = "--- a/f.py\n+++ b/f.py\n@@ -0,1 +1,1 @@\n-old\n+new\n"
    patch = patch_applier.parse_unified_diff(diff)[0]
    with pytest.raises(AppError) as exc_info:
        patch_applier.apply_file_patch("old\n", patch)
    assert exc_info.value.code == "PATCH_APPLY_FAILED"


@pytest.mark.asyncio
async def test_human_approval_does_not_fallback_to_mutable_last_indexed_sha(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Invariant: empty state['commit_sha'] must NOT fall back to mutable repositories.last_indexed_sha."""

    class _Cursor:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def execute(self, *args, **kwargs):
            return None

        async def fetchone(self):
            return ("enc", "owner/repo", "main", "new_reindexed_sha")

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

    monkeypatch.setattr(main_graph, "get_pool", lambda: _Pool())
    monkeypatch.setattr(main_graph, "decrypt_token", lambda _enc: "ghp_test")
    monkeypatch.setattr(patch_applier, "get_branch_head_sha", AsyncMock(return_value="new_reindexed_sha"))
    approval_mock = AsyncMock()
    monkeypatch.setattr(main_graph, "create_or_replace_pending_approval", approval_mock)

    out = await main_graph.human_approval_node(
        {
            "run_id": str(uuid4()),
            "user_id": str(uuid4()),
            "commit_sha": "",
            "user_request": "Fix bug",
            "proposed_patch_diff": "--- a/x.py\n+++ b/x.py\n@@ -1,1 +1,1 @@\n-a\n+b\n",
        }
    )
    assert out["pr_approval_status"] == "not_requested"
    assert out["errors"][0]["code"] == "MISSING_BASE_COMMIT"
    assert approval_mock.await_count == 0

