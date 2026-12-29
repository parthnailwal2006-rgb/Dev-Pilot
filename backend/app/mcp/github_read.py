import asyncio
import base64
import io
import logging
import re
import secrets
import tarfile
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from urllib.parse import quote, urlparse

import httpx
from pydantic import BaseModel, ValidationError

from app.core.errors import AppError

GITHUB_API = "https://api.github.com"
DEFAULT_TIMEOUT = httpx.Timeout(20.0, connect=10.0)
DEFAULT_LIMITS = httpx.Limits(max_connections=20, max_keepalive_connections=10)
MAX_RETRIES = 3
RETRY_DELAYS = (1.0, 2.0, 4.0)
MAX_RETRY_WAIT_SECONDS = 30.0
MAX_REPO_PAGES = 20
TRANSIENT_STATUS_CODES = {429, 502, 503, 504}

_NEXT_LINK_RE = re.compile(r'<([^>]+)>;\s*rel="next"')

logger = logging.getLogger("devpilot.github")


class GitHubRepoItem(BaseModel):
    id: int
    full_name: str
    default_branch: str | None = "main"
    language: str | None = None


class _GitHubRefObject(BaseModel):
    sha: str


class GitHubRefResponse(BaseModel):
    object: _GitHubRefObject


class GitHubTreeEntry(BaseModel):
    path: str
    type: str
    mode: str = "100644"
    size: int = 0


class GitHubTreeResponse(BaseModel):
    truncated: bool = False
    tree: list[GitHubTreeEntry] = []


def _headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _jitter() -> float:
    return secrets.randbelow(250) / 1000.0


def create_github_client() -> httpx.AsyncClient:
    """Create a configured async HTTP client for GitHub REST calls."""
    return httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, limits=DEFAULT_LIMITS)


@asynccontextmanager
async def _use_client(client: httpx.AsyncClient | None) -> AsyncIterator[httpx.AsyncClient]:
    if client is not None:
        yield client
        return
    async with create_github_client() as temp_client:
        yield temp_client


def _parse_retry_wait(resp: httpx.Response, attempt: int) -> float | None:
    retry_after = resp.headers.get("Retry-After")
    if retry_after is not None:
        try:
            wait = float(retry_after)
            return wait if 0 <= wait <= MAX_RETRY_WAIT_SECONDS else None
        except ValueError:
            pass
    return RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)]


def _raise_for_github_status(resp: httpx.Response, context: str) -> None:
    status = resp.status_code
    if status == 401:
        raise AppError("GITHUB_UNAUTHORIZED", f"GitHub authentication failed while {context}.", 401)
    if status == 403:
        if resp.headers.get("X-RateLimit-Remaining") == "0":
            raise AppError("GITHUB_RATE_LIMITED", f"GitHub rate limit exceeded while {context}.", 429)
        raise AppError("GITHUB_FORBIDDEN", f"GitHub permission denied while {context}.", 403)
    if status == 404:
        raise AppError("GITHUB_NOT_FOUND", f"GitHub resource not found while {context}.", 404)
    if status == 429:
        raise AppError("GITHUB_RATE_LIMITED", f"GitHub rate limit exceeded while {context}.", 429)
    raise AppError("GITHUB_API_ERROR", f"GitHub request failed while {context} ({status}).", 502)


async def _github_get(
    client: httpx.AsyncClient,
    url: str,
    token: str,
    context: str,
    params: dict | None = None,
) -> httpx.Response:
    last_exc: Exception | None = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            resp = await client.get(url, headers=_headers(token), params=params)
        except httpx.TimeoutException as exc:
            last_exc = exc
            if attempt < MAX_RETRIES:
                await asyncio.sleep(RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)] + _jitter())
                continue
            raise AppError("GITHUB_TIMEOUT", f"GitHub request timed out while {context}.", 504) from exc
        except httpx.HTTPError as exc:
            last_exc = exc
            if attempt < MAX_RETRIES:
                await asyncio.sleep(RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)] + _jitter())
                continue
            raise AppError("GITHUB_NETWORK_ERROR", f"GitHub network error while {context}.", 502) from exc

        if resp.status_code == 200:
            return resp

        is_rate_limit_403 = resp.status_code == 403 and resp.headers.get("X-RateLimit-Remaining") == "0"
        if (resp.status_code in TRANSIENT_STATUS_CODES or is_rate_limit_403) and attempt < MAX_RETRIES:
            wait = _parse_retry_wait(resp, attempt)
            if wait is not None:
                await asyncio.sleep(wait + _jitter())
                continue

        _raise_for_github_status(resp, context)

    raise AppError("GITHUB_NETWORK_ERROR", f"GitHub request failed while {context}.", 502) from last_exc


def _parse_next_link(link_header: str | None) -> str | None:
    if not link_header:
        return None
    match = _NEXT_LINK_RE.search(link_header)
    if not match:
        return None
    next_url = match.group(1)
    parsed = urlparse(next_url)
    if parsed.scheme != "https" or parsed.netloc != "api.github.com":
        raise AppError("GITHUB_INVALID_RESPONSE", "Untrusted GitHub pagination URL rejected.", 502)
    return next_url


async def list_user_repos(
    token: str,
    per_page: int = 50,
    client: httpx.AsyncClient | None = None,
) -> list[dict]:
    """List all repositories accessible to the user, following GitHub pagination links."""
    repos: list[dict] = []
    next_url: str | None = f"{GITHUB_API}/user/repos"
    params: dict | None = {"sort": "updated", "per_page": per_page}

    async with _use_client(client) as active_client:
        for _ in range(MAX_REPO_PAGES):
            if not next_url:
                break
            resp = await _github_get(active_client, next_url, token, "listing repositories", params=params)
            params = None  # Subsequent Link URLs already include query parameters
            try:
                raw_items = resp.json()
                if not isinstance(raw_items, list):
                    raise TypeError("Expected a JSON list of repositories")
                for item in raw_items:
                    validated = GitHubRepoItem.model_validate(item)
                    repos.append(validated.model_dump())
            except (ValueError, TypeError, ValidationError) as exc:
                raise AppError("GITHUB_INVALID_RESPONSE", "Malformed repository list from GitHub.", 502) from exc
            next_url = _parse_next_link(resp.headers.get("Link"))

    return repos


_REPO_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _validate_repo_full_name(full_name: str) -> str:
    """Ensure repository identifier is strictly 'owner/repo' with no traversal or URL metacharacters."""
    cleaned = full_name.strip()
    parts = cleaned.split("/")
    if (
        len(parts) != 2
        or any(not p or p in {".", ".."} or not _REPO_SEGMENT_RE.fullmatch(p) for p in parts)
    ):
        raise AppError("INVALID_REPO", "Repository name must be in 'owner/repo' format.", 400)
    return f"{parts[0]}/{parts[1]}"


def _validate_repo_file_path(path: str) -> str:
    """Reject traversal, absolute, backslash, or empty paths before constructing GitHub API URLs."""
    if not path or path.startswith(("/", "\\")) or "\\" in path or "\x00" in path or "//" in path:
        raise AppError("INVALID_FILE_PATH", f"Invalid repository file path '{path}'.", 400)
    parts = path.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise AppError("INVALID_FILE_PATH", f"Path traversal is forbidden in '{path}'.", 400)
    return path


async def get_branch_head_sha(
    token: str,
    full_name: str,
    branch: str,
    client: httpx.AsyncClient | None = None,
) -> str:
    """Resolve the HEAD commit SHA for a repository branch."""
    safe_repo = _validate_repo_full_name(full_name)
    encoded_branch = quote(branch, safe="/")
    url = f"{GITHUB_API}/repos/{safe_repo}/git/ref/heads/{encoded_branch}"
    async with _use_client(client) as active_client:
        resp = await _github_get(active_client, url, token, f"resolving branch '{branch}'")
    try:
        parsed = GitHubRefResponse.model_validate(resp.json())
        return parsed.object.sha
    except (ValueError, ValidationError) as exc:
        raise AppError("GITHUB_INVALID_RESPONSE", f"Malformed branch ref response for '{branch}'.", 502) from exc


async def get_repo_tree(
    token: str,
    full_name: str,
    sha: str,
    client: httpx.AsyncClient | None = None,
) -> GitHubTreeResponse:
    """Fetch the recursive Git tree for a commit SHA, preserving truncation status."""
    safe_repo = _validate_repo_full_name(full_name)
    url = f"{GITHUB_API}/repos/{safe_repo}/git/trees/{quote(sha, safe='')}"
    async with _use_client(client) as active_client:
        resp = await _github_get(active_client, url, token, "fetching repository tree", params={"recursive": "1"})
    try:
        parsed = GitHubTreeResponse.model_validate(resp.json())
    except (ValueError, ValidationError) as exc:
        raise AppError("GITHUB_INVALID_RESPONSE", "Malformed repository tree response from GitHub.", 502) from exc
    if parsed.truncated:
        logger.warning("GitHub tree truncated for repo=%s sha=%s", safe_repo, sha)
    return parsed


async def get_file_content(
    token: str,
    full_name: str,
    path: str,
    ref: str,
    client: httpx.AsyncClient | None = None,
) -> str:
    """Fetch and strictly UTF-8-decode a single file's content from GitHub."""
    safe_repo = _validate_repo_full_name(full_name)
    safe_path = _validate_repo_file_path(path)
    url = f"{GITHUB_API}/repos/{safe_repo}/contents/{quote(safe_path, safe='/')}"
    async with _use_client(client) as active_client:
        resp = await _github_get(active_client, url, token, f"reading '{path}'", params={"ref": ref})
    try:
        payload = resp.json()
    except ValueError as exc:
        raise AppError("GITHUB_INVALID_RESPONSE", f"Malformed JSON for file '{path}'.", 502) from exc

    if not isinstance(payload, dict) or payload.get("encoding") != "base64":
        raise AppError("GITHUB_FILE_UNSUPPORTED", f"Unsupported or oversized file encoding for '{path}'.", 422)
    content = payload.get("content")
    size = int(payload.get("size") or 0)
    if content is None or (content == "" and size > 0):
        raise AppError("GITHUB_FILE_UNSUPPORTED", f"Unsupported or oversized file encoding for '{path}'.", 422)
    if content == "" and size == 0:
        return ""

    try:
        raw_bytes = base64.b64decode(payload["content"])
        return raw_bytes.decode("utf-8")
    except (ValueError, UnicodeDecodeError) as exc:
        raise AppError("GITHUB_INVALID_ENCODING", f"File '{path}' is not valid UTF-8.", 422) from exc


async def get_repo_archive_files(
    token: str,
    full_name: str,
    ref: str,
    *,
    max_files: int = 200,
    max_file_bytes: int = 200_000,
    max_total_bytes: int = 8_000_000,
    max_archive_bytes: int = 50_000_000,
    file_filter: Callable[[str, int], bool] | None = None,
    client: httpx.AsyncClient | None = None,
) -> tuple[dict[str, str], bool]:
    """Download a repository tarball at ``ref`` and safely extract eligible UTF-8 text files.

    Returns ``(files, truncated)`` in one HTTP request (following GitHub's archive redirect)
    instead of issuing one REST call per file.
    """
    safe_repo = _validate_repo_full_name(full_name)
    encoded_ref = quote(ref.strip(), safe="")
    if not encoded_ref:
        raise AppError("INVALID_REF", "Repository ref must not be empty.", 400)
    url = f"{GITHUB_API}/repos/{safe_repo}/tarball/{encoded_ref}"

    async with _use_client(client) as active_client:
        archive_bytes = b""
        for attempt in range(MAX_RETRIES + 1):
            try:
                async with active_client.stream(
                    "GET",
                    url,
                    headers=_headers(token),
                    follow_redirects=True,
                ) as resp:
                    if resp.status_code == 200:
                        chunks: list[bytes] = []
                        received = 0
                        async for chunk in resp.aiter_bytes():
                            received += len(chunk)
                            if received > max_archive_bytes:
                                raise AppError(
                                    "GITHUB_ARCHIVE_TOO_LARGE",
                                    "Repository archive exceeds maximum allowed download size.",
                                    413,
                                )
                            chunks.append(chunk)
                        archive_bytes = b"".join(chunks)
                        break

                    is_rate_limit_403 = (
                        resp.status_code == 403 and resp.headers.get("X-RateLimit-Remaining") == "0"
                    )
                    if (resp.status_code in TRANSIENT_STATUS_CODES or is_rate_limit_403) and attempt < MAX_RETRIES:
                        wait = _parse_retry_wait(resp, attempt)
                        if wait is not None:
                            await asyncio.sleep(wait + _jitter())
                            continue
                    _raise_for_github_status(resp, "downloading repository archive")
            except httpx.TimeoutException as exc:
                if attempt < MAX_RETRIES:
                    await asyncio.sleep(RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)] + _jitter())
                    continue
                raise AppError("GITHUB_TIMEOUT", "GitHub request timed out while downloading repository archive.", 504) from exc
            except httpx.HTTPError as exc:
                if attempt < MAX_RETRIES:
                    await asyncio.sleep(RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)] + _jitter())
                    continue
                raise AppError("GITHUB_NETWORK_ERROR", "GitHub network error while downloading repository archive.", 502) from exc

    files: dict[str, str] = {}
    total_bytes = 0
    truncated = False

    try:
        with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as tf:
            for member in tf.getmembers():
                # Strictly allow regular files only (no symlinks, hardlinks, devices, FIFOs).
                if not member.isfile():
                    continue
                raw_name = member.name.lstrip("./")
                if "/" not in raw_name:
                    continue
                # GitHub tarballs wrap contents in a single top-level "<owner>-<repo>-<sha>/" directory.
                rel_path = raw_name.split("/", 1)[1]
                try:
                    safe_rel = _validate_repo_file_path(rel_path)
                except AppError:
                    continue
                if member.size > max_file_bytes:
                    truncated = True
                    continue
                if file_filter is not None and not file_filter(safe_rel, member.size):
                    continue
                if len(files) >= max_files:
                    truncated = True
                    break
                extracted = tf.extractfile(member)
                if extracted is None:
                    continue
                raw_content = extracted.read(max_file_bytes + 1)
                if len(raw_content) > max_file_bytes:
                    truncated = True
                    continue
                try:
                    text = raw_content.decode("utf-8")
                except UnicodeDecodeError:
                    continue
                encoded_len = len(text.encode("utf-8"))
                if total_bytes + encoded_len > max_total_bytes:
                    truncated = True
                    break
                files[safe_rel] = text
                total_bytes += encoded_len
    except (tarfile.TarError, OSError) as exc:
        raise AppError("GITHUB_INVALID_RESPONSE", "Malformed repository archive from GitHub.", 502) from exc

    if truncated:
        logger.warning("GitHub archive workspace truncated for repo=%s ref=%s", safe_repo, ref)
    return files, truncated
