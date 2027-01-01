import re
from typing import Any

from app.core.authz import verify_repo_ownership
from app.rag.retriever import hybrid_search

_IGNORED_FOLDER_WORDS = frozenset(
    {
        "the", "this", "that", "my", "our", "all", "code", "codes", "file", "files",
        "repo", "repository", "project", "source", "main", "root", "entire", "whole",
        "app", "folder", "directory", "dir", "module", "package",
        "inspect", "analyze", "analyse", "check", "review", "scan", "audit",
        "fix", "debug", "test", "update", "refactor", "read", "find", "search",
        "inside", "within", "under", "from", "into", "about", "for", "of", "in", "on", "to",
    }
)
_FOLDER_BEFORE_RE = re.compile(
    r"\b([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)\s+(?:folder|directory|dir|package)\b",
    re.IGNORECASE,
)
_FOLDER_AFTER_RE = re.compile(
    r"\b(?:folder|directory|dir)\s+([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)\b",
    re.IGNORECASE,
)
_EXPLICIT_PATH_RE = re.compile(
    r"\b([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+/?)\b"
)


def _extract_path_filter(text: str) -> str | None:
    """Extract an optional repo folder/path scope mentioned in the user request."""
    if not text:
        return None
    for match in _EXPLICIT_PATH_RE.finditer(text):
        prefix = text[max(0, match.start() - 3) : match.start()]
        if prefix == "://":
            continue
        candidate = match.group(1).strip("/")
        if candidate and ".." not in candidate.split("/"):
            return candidate
    for pattern in (_FOLDER_BEFORE_RE, _FOLDER_AFTER_RE):
        for match in pattern.finditer(text):
            candidate = match.group(1).strip("/.")
            if candidate and candidate.lower() not in _IGNORED_FOLDER_WORDS:
                return candidate
    return None


def _deduplicate_contained_chunks(chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop child AST chunks wholly contained within a larger retrieved chunk of the same file.

    Keeps full symbol-level granularity in Neon pgvector for exact symbol retrieval while
    preventing overlapping duplicate lines from wasting LLM context tokens.
    """
    ordered = sorted(
        chunks,
        key=lambda c: (
            str(c.get("file_path") or ""),
            int(c.get("start_line") or 0),
            -(int(c.get("end_line") or 0) - int(c.get("start_line") or 0)),
        ),
    )
    kept: list[dict[str, Any]] = []
    kept_ranges: dict[str, list[tuple[int, int]]] = {}
    for chunk in ordered:
        fp = str(chunk.get("file_path") or "")
        start = int(chunk.get("start_line") or 0)
        end = int(chunk.get("end_line") or 0)
        ranges = kept_ranges.setdefault(fp, [])
        if any(ks <= start and end <= ke for ks, ke in ranges):
            continue
        ranges.append((start, end))
        kept.append(chunk)
    return kept


async def codebase_node(state: dict[str, Any]) -> dict[str, Any]:
    user_id = str(state.get("user_id") or "")
    repo_id = str(state.get("repo_id") or "")
    if user_id and repo_id:
        await verify_repo_ownership(user_id, repo_id)

    raw_query = state.get("search_query")
    user_request = str(state.get("user_request") or "").strip()
    query = (raw_query.strip() if isinstance(raw_query, str) else "") or user_request
    if not query or not repo_id:
        return {"retrieved_chunk_ids": [], "retrieved_chunks": [], "retrieved_context_summary": ""}

    path_filter = _extract_path_filter(user_request) or _extract_path_filter(query)
    if path_filter:
        chunks = await hybrid_search(repo_id=repo_id, query=query, top_k=8, path_filter=path_filter)
        if not chunks:
            chunks = await hybrid_search(repo_id=repo_id, query=query, top_k=8)
    else:
        chunks = await hybrid_search(repo_id=repo_id, query=query, top_k=8)
    deduped = _deduplicate_contained_chunks(chunks)
    summary_parts = [
        f"FILE: {c['file_path']}:{c['start_line']}-{c['end_line']} ({c.get('symbol_name') or 'block'})\n{c['content']}"
        for c in deduped
    ]
    return {
        "retrieved_chunk_ids": [c["id"] for c in deduped],
        "retrieved_chunks": summary_parts,
        "retrieved_context_summary": "\n\n---\n\n".join(summary_parts),
    }
