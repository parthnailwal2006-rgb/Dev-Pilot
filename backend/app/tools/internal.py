import re
from typing import Literal

from langchain_core.tools import BaseTool, tool

from app.core.authz import parse_uuid, verify_repo_ownership
from app.db.langgraph_memory import (
    get_store,
    lessons_namespace,
    prefs_namespace,
    repo_context_namespace,
)
from app.rag.retriever import hybrid_search

MAX_MEMORY_SUMMARY_CHARS = 2000
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_TAG_ESCAPE_RE = re.compile(r"</?\s*untrusted_repo_memory\s*>", re.IGNORECASE)


def sanitize_memory_text(text: str, max_chars: int = MAX_MEMORY_SUMMARY_CHARS) -> str:
    """Strip control characters and delimiter-escape tags before persisting or injecting memory."""
    cleaned = _CONTROL_CHARS_RE.sub("", text.strip())
    cleaned = _TAG_ESCAPE_RE.sub("[filtered-tag]", cleaned)
    return cleaned[:max_chars]


def build_internal_tools(user_id: str, repo_id: str) -> list[BaseTool]:
    """Create LangChain tools bound to trusted runtime `user_id` and `repo_id`.

    Neither `user_id` nor `repo_id` is exposed in the LLM-facing tool schemas,
    preventing the model from spoofing another user's or repository's identifiers.
    """
    trusted_user_id = parse_uuid(user_id, code="INVALID_USER_ID", label="user ID")
    trusted_repo_id = parse_uuid(repo_id, code="INVALID_REPO_ID", label="repository ID")

    @tool
    async def search_repo_code(query: str, symbol_hint: str | None = None) -> list[dict]:
        """Search indexed repository code using exact symbol lookup + hybrid pgvector/tsvector RRF."""
        await verify_repo_ownership(trusted_user_id, trusted_repo_id)
        if not query.strip() and not (symbol_hint and symbol_hint.strip()):
            return []
        return await hybrid_search(
            repo_id=trusted_repo_id,
            query=query,
            symbol_hint=symbol_hint,
            top_k=8,
        )

    @tool
    async def read_repo_memory(
        category: Literal["prefs", "repo_context", "lessons"] = "repo_context",
        limit: int = 5,
    ) -> list[dict]:
        """Read scoped long-term memory entries from AsyncPostgresStore for the active user/repo."""
        if category == "prefs":
            ns: tuple[str, ...] = prefs_namespace(trusted_user_id)
        else:
            await verify_repo_ownership(trusted_user_id, trusted_repo_id)
            ns = (
                lessons_namespace(trusted_user_id, trusted_repo_id)
                if category == "lessons"
                else repo_context_namespace(trusted_user_id, trusted_repo_id)
            )
        items = await get_store().asearch(ns, limit=max(1, min(limit, 20)))
        return [{"key": item.key, "value": item.value} for item in items]

    @tool
    async def write_repo_memory(
        key: str,
        summary: str,
        category: Literal["prefs", "repo_context", "lessons"] = "lessons",
    ) -> dict[str, str]:
        """Persist a concise, sanitized long-term memory note into AsyncPostgresStore."""
        clean_key = key.strip()[:120]
        if not clean_key:
            return {"status": "skipped", "reason": "empty_key"}
        clean_summary = sanitize_memory_text(summary)
        if not clean_summary:
            return {"status": "skipped", "reason": "empty_summary"}

        if category == "prefs":
            ns: tuple[str, ...] = prefs_namespace(trusted_user_id)
        else:
            await verify_repo_ownership(trusted_user_id, trusted_repo_id)
            ns = (
                lessons_namespace(trusted_user_id, trusted_repo_id)
                if category == "lessons"
                else repo_context_namespace(trusted_user_id, trusted_repo_id)
            )
        await get_store().aput(ns, clean_key, {"summary": clean_summary})
        return {"status": "saved", "key": clean_key}

    return [search_repo_code, read_repo_memory, write_repo_memory]
