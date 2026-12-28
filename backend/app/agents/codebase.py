from typing import Any

from app.core.authz import verify_repo_ownership
from app.rag.retriever import hybrid_search


async def codebase_node(state: dict[str, Any]) -> dict[str, Any]:
    user_id = str(state.get("user_id") or "")
    repo_id = str(state.get("repo_id") or "")
    if user_id and repo_id:
        await verify_repo_ownership(user_id, repo_id)

    raw_query = state.get("search_query")
    query = (raw_query.strip() if isinstance(raw_query, str) else "") or str(state.get("user_request") or "").strip()
    if not query or not repo_id:
        return {"retrieved_chunk_ids": [], "retrieved_chunks": [], "retrieved_context_summary": ""}

    chunks = await hybrid_search(repo_id=repo_id, query=query, top_k=8)
    summary_parts = [
        f"FILE: {c['file_path']}:{c['start_line']}-{c['end_line']} ({c.get('symbol_name') or 'block'})\n{c['content']}"
        for c in chunks
    ]
    return {
        "retrieved_chunk_ids": [c["id"] for c in chunks],
        "retrieved_chunks": summary_parts,
        "retrieved_context_summary": "\n\n---\n\n".join(summary_parts),
    }
