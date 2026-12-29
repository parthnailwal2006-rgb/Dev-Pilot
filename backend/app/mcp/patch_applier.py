"""Deterministic in-memory unified-diff parser and applier.

Applies LLM-generated unified diffs onto exact base files fetched from GitHub
at the indexed `commit_sha`, producing full file contents for `push_files` with
zero extra LLM tokens and zero subprocess calls.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import httpx

from app.core.errors import AppError
from app.mcp.github_read import (
    create_github_client,
    get_branch_head_sha,
    get_file_content,
)
from app.mcp.github_write import _validate_commit_paths

_HUNK_HEADER_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: .*)?$")
_UNSUPPORTED_META_PREFIXES = (
    "GIT binary patch",
    "Binary files ",
    "rename from ",
    "rename to ",
    "old mode ",
    "new mode ",
)


@dataclass(frozen=True)
class PatchHunk:
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    lines: tuple[str, ...]
    old_has_trailing_newline: bool = True
    new_has_trailing_newline: bool = True


@dataclass(frozen=True)
class FilePatch:
    file_path: str
    is_new_file: bool
    hunks: tuple[PatchHunk, ...]


def _strip_diff_prefix(raw_path: str) -> str:
    """Strip standard git unified-diff prefixes (`a/` or `b/`) and optional timestamps."""
    path = raw_path.split("\t", 1)[0].strip()
    if path == "/dev/null":
        return path
    if path.startswith(("a/", "b/")):
        return path[2:]
    return path


def _normalize_lines(text: str) -> list[str]:
    """Split text into logical lines without newline endings."""
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def parse_unified_diff(diff_text: str) -> list[FilePatch]:
    """Parse a unified diff string into validated `FilePatch` objects.

    Supports modifying existing UTF-8 text files and creating new text files
    (`--- /dev/null`). Rejects file deletions, binary patches, mode/rename
    headers, path traversal, duplicate file targets, and malformed hunks.
    """
    if not isinstance(diff_text, str) or not diff_text.strip():
        raise AppError("EMPTY_PATCH", "Patch diff is empty.", 400)

    raw_lines = _normalize_lines(diff_text)
    if raw_lines and raw_lines[-1] == "":
        raw_lines.pop()
    patches: list[FilePatch] = []
    seen_paths: set[str] = set()
    i = 0
    total = len(raw_lines)

    while i < total:
        line = raw_lines[i]
        if any(line.startswith(prefix) for prefix in _UNSUPPORTED_META_PREFIXES):
            raise AppError("UNSUPPORTED_PATCH", f"Unsupported git diff metadata: '{line}'.", 422)

        if not line.startswith("--- "):
            i += 1
            continue

        if i + 1 >= total or not raw_lines[i + 1].startswith("+++ "):
            raise AppError("PATCH_APPLY_FAILED", "Malformed unified diff: missing '+++' header after '---'.", 422)

        old_path = _strip_diff_prefix(line[4:])
        new_path = _strip_diff_prefix(raw_lines[i + 1][4:])
        i += 2

        if new_path == "/dev/null":
            raise AppError("UNSUPPORTED_PATCH", f"File deletion patches are not allowed ('{old_path}').", 422)

        is_new_file = old_path == "/dev/null"
        if not is_new_file and old_path != new_path:
            raise AppError(
                "UNSUPPORTED_PATCH",
                f"Mismatched diff paths ('{old_path}' -> '{new_path}'); renames are not supported.",
                422,
            )

        _validate_commit_paths({new_path: ""})
        if new_path in seen_paths:
            raise AppError("PATCH_APPLY_FAILED", f"Duplicate patch section for '{new_path}'.", 422)
        seen_paths.add(new_path)

        hunks: list[PatchHunk] = []
        while i < total:
            cur = raw_lines[i]
            if cur.startswith(("--- ", "diff --git ")):
                break
            if any(cur.startswith(prefix) for prefix in _UNSUPPORTED_META_PREFIXES):
                raise AppError("UNSUPPORTED_PATCH", f"Unsupported git diff metadata: '{cur}'.", 422)
            if not cur.startswith("@@ "):
                if not cur.strip() or cur.startswith("index "):
                    i += 1
                    continue
                raise AppError("PATCH_APPLY_FAILED", f"Unexpected line in diff for '{new_path}': '{cur}'.", 422)

            match = _HUNK_HEADER_RE.match(cur)
            if match is None:
                raise AppError("PATCH_APPLY_FAILED", f"Invalid hunk header for '{new_path}': '{cur}'.", 422)

            old_start = int(match.group(1))
            old_count = int(match.group(2)) if match.group(2) is not None else 1
            new_start = int(match.group(3))
            new_count = int(match.group(4)) if match.group(4) is not None else 1
            i += 1

            hunk_lines: list[str] = []
            seen_old = 0
            seen_new = 0
            last_kind = ""
            old_has_nl = True
            new_has_nl = True

            while i < total and (seen_old < old_count or seen_new < new_count):
                hl = raw_lines[i]
                if hl.startswith("\\ No newline at end of file"):
                    if last_kind in {"-", " "}:
                        old_has_nl = False
                    if last_kind in {"+", " "}:
                        new_has_nl = False
                    i += 1
                    continue
                if not hl:
                    if is_new_file:
                        raise AppError(
                            "PATCH_APPLY_FAILED",
                            f"Unexpected blank line in new file hunk for '{new_path}'.",
                            422,
                        )
                    # Blank trailing line can occur when diff context lines drop their leading space
                    hunk_lines.append(" ")
                    seen_old += 1
                    seen_new += 1
                    last_kind = " "
                    i += 1
                    continue

                prefix = hl[0]
                if prefix == " ":
                    seen_old += 1
                    seen_new += 1
                elif prefix == "-":
                    seen_old += 1
                elif prefix == "+":
                    seen_new += 1
                else:
                    raise AppError(
                        "PATCH_APPLY_FAILED",
                        f"Invalid hunk line prefix in '{new_path}': '{hl}'.",
                        422,
                    )
                last_kind = prefix
                hunk_lines.append(hl)
                i += 1

            # Consume an optional '\ No newline at end of file' right after the final hunk line
            if i < total and raw_lines[i].startswith("\\ No newline at end of file"):
                if last_kind in {"-", " "}:
                    old_has_nl = False
                if last_kind in {"+", " "}:
                    new_has_nl = False
                i += 1

            if seen_old != old_count or seen_new != new_count:
                raise AppError(
                    "PATCH_APPLY_FAILED",
                    (
                        f"Hunk line count mismatch in '{new_path}': "
                        f"expected (-{old_count}, +{new_count}), got (-{seen_old}, +{seen_new})."
                    ),
                    422,
                )

            hunks.append(
                PatchHunk(
                    old_start=old_start,
                    old_count=old_count,
                    new_start=new_start,
                    new_count=new_count,
                    lines=tuple(hunk_lines),
                    old_has_trailing_newline=old_has_nl,
                    new_has_trailing_newline=new_has_nl,
                )
            )

        if not hunks:
            raise AppError("PATCH_APPLY_FAILED", f"No hunks found for '{new_path}'.", 422)

        patches.append(FilePatch(file_path=new_path, is_new_file=is_new_file, hunks=tuple(hunks)))

    if not patches:
        raise AppError("PATCH_APPLY_FAILED", "No valid file patches found in unified diff.", 422)

    return patches


def _split_preserving_meta(text: str) -> tuple[list[str], str, bool]:
    """Split file content into lines while capturing line-ending style and trailing newline."""
    newline = "\r\n" if "\r\n" in text else "\n"
    if text == "":
        return [], newline, False
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    has_trailing_nl = normalized.endswith("\n")
    if has_trailing_nl:
        normalized = normalized[:-1]
    return normalized.split("\n"), newline, has_trailing_nl


def apply_file_patch(original_content: str, patch: FilePatch) -> str:
    """Strictly apply a parsed `FilePatch` to `original_content`.

    Raises `AppError('PATCH_APPLY_FAILED', ..., 422)` if any line number,
    context line, or deletion line does not match the original file verbatim.
    """
    if patch.is_new_file:
        out_lines: list[str] = []
        trailing_nl = True
        for hunk in patch.hunks:
            if hunk.old_count != 0:
                raise AppError("PATCH_APPLY_FAILED", f"New file '{patch.file_path}' hunk must have old_count=0.", 422)
            for hl in hunk.lines:
                if not hl.startswith("+"):
                    raise AppError("PATCH_APPLY_FAILED", f"New file '{patch.file_path}' must contain only '+' lines.", 422)
                out_lines.append(hl[1:])
            trailing_nl = hunk.new_has_trailing_newline
        result = "\n".join(out_lines)
        if trailing_nl and out_lines:
            result += "\n"
        return result

    orig_lines, newline, trailing_nl = _split_preserving_meta(original_content)
    result_lines: list[str] = []
    cursor = 0

    for hunk in patch.hunks:
        if hunk.old_start < 1:
            if hunk.old_count != 0:
                raise AppError(
                    "PATCH_APPLY_FAILED",
                    f"Invalid hunk start line {hunk.old_start} with non-zero old_count in '{patch.file_path}'.",
                    422,
                )
            target_idx = 0
        else:
            # In unified diff format, pure insertions (old_count == 0) specify
            # the 1-based line AFTER which to insert (i.e. 0-based index == old_start).
            target_idx = hunk.old_start if hunk.old_count == 0 else hunk.old_start - 1

        # If LLM hunk start line drifted, align ONLY when the exact verbatim
        # old/context sequence occurs uniquely (exactly once) in orig_lines[cursor:].
        if hunk.old_count > 0:
            expected_old = [hl[1:] for hl in hunk.lines if hl[0] in {" ", "-"}]
            at_header_matches = (
                cursor <= target_idx
                and target_idx + len(expected_old) <= len(orig_lines)
                and orig_lines[target_idx : target_idx + len(expected_old)] == expected_old
            )
            if not at_header_matches and expected_old:
                exact_matches = [
                    pos
                    for pos in range(cursor, len(orig_lines) - len(expected_old) + 1)
                    if orig_lines[pos : pos + len(expected_old)] == expected_old
                ]
                if len(exact_matches) == 1:
                    target_idx = exact_matches[0]

        if target_idx < cursor or target_idx > len(orig_lines):
            raise AppError(
                "PATCH_APPLY_FAILED",
                f"Hunk start line {hunk.old_start} out of range for '{patch.file_path}'.",
                422,
            )

        result_lines.extend(orig_lines[cursor:target_idx])
        idx = target_idx

        for hl in hunk.lines:
            prefix = hl[0]
            content = hl[1:]
            if prefix == " ":
                if idx >= len(orig_lines) or orig_lines[idx] != content:
                    raise AppError(
                        "PATCH_APPLY_FAILED",
                        f"Context line mismatch in '{patch.file_path}' at line {idx + 1}.",
                        422,
                    )
                result_lines.append(orig_lines[idx])
                idx += 1
            elif prefix == "-":
                if idx >= len(orig_lines) or orig_lines[idx] != content:
                    raise AppError(
                        "PATCH_APPLY_FAILED",
                        f"Deletion line mismatch in '{patch.file_path}' at line {idx + 1}.",
                        422,
                    )
                idx += 1
            elif prefix == "+":
                result_lines.append(content)

        cursor = idx
        if cursor == len(orig_lines):
            if not hunk.new_has_trailing_newline:
                trailing_nl = False
            elif not hunk.old_has_trailing_newline and hunk.new_has_trailing_newline:
                trailing_nl = True

    result_lines.extend(orig_lines[cursor:])
    merged = newline.join(result_lines)
    if trailing_nl and result_lines:
        merged += newline
    return merged


async def build_files_to_commit_from_diff(
    *,
    diff_text: str,
    token: str,
    full_name: str,
    default_branch: str,
    expected_commit_sha: str,
    client: httpx.AsyncClient | None = None,
) -> dict[str, str]:
    """Verify base `commit_sha`, fetch target files from GitHub, and apply unified diff in memory."""
    expected_sha = (expected_commit_sha or "").strip()
    if not expected_sha:
        raise AppError(
            "MISSING_BASE_COMMIT",
            "Missing indexed base commit_sha for safe patch application. Re-index the repository first.",
            409,
        )

    patches = parse_unified_diff(diff_text)

    if client is not None:
        return await _apply_with_client(client, patches, token, full_name, default_branch, expected_sha)

    async with create_github_client() as shared_client:
        return await _apply_with_client(shared_client, patches, token, full_name, default_branch, expected_sha)


async def _apply_with_client(
    client: httpx.AsyncClient,
    patches: list[FilePatch],
    token: str,
    full_name: str,
    default_branch: str,
    expected_sha: str,
) -> dict[str, str]:
    latest_sha = await get_branch_head_sha(token, full_name, default_branch, client=client)
    if latest_sha != expected_sha:
        raise AppError(
            "STALE_BASE_COMMIT",
            (
                f"Branch '{default_branch}' moved from {expected_sha[:8]} to {latest_sha[:8]} "
                "since this run started. Re-index and re-run before creating a PR."
            ),
            409,
        )

    files_to_commit: dict[str, str] = {}
    for patch in patches:
        if patch.is_new_file:
            try:
                await get_file_content(
                    token,
                    full_name,
                    patch.file_path,
                    ref=expected_sha,
                    client=client,
                )
            except AppError as exc:
                if exc.code != "GITHUB_NOT_FOUND":
                    raise
            else:
                raise AppError(
                    "PATCH_APPLY_FAILED",
                    f"Refusing to overwrite existing file '{patch.file_path}' with a new-file patch.",
                    422,
                )
            files_to_commit[patch.file_path] = apply_file_patch("", patch)
            continue
        original = await get_file_content(
            token,
            full_name,
            patch.file_path,
            ref=expected_sha,
            client=client,
        )
        files_to_commit[patch.file_path] = apply_file_patch(original, patch)

    return files_to_commit
