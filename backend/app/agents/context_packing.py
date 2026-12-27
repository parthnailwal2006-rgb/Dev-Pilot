"""Whole-chunk context packing helper to avoid mid-function truncation."""

CHUNK_SEPARATOR = "\n\n---\n\n"


def pack_context_chunks(
    context: str | list[str],
    *,
    max_chars: int,
    agent_name: str,
) -> tuple[str, list[str], bool]:
    """Pack complete RAG chunks in relevance order up to `max_chars`.

    Accepts either a `list[str]` of individual chunks (preferred, immune to delimiter
    collisions) or a legacy `CHUNK_SEPARATOR`-joined string.
    Returns `(packed_context, limitations, single_chunk_too_large)`.
    If even the #1 chunk alone exceeds `max_chars`, returns `("", [warning], True)`
    so callers stop instead of sending a mid-function truncated chunk to the LLM.
    """
    if isinstance(context, list):
        chunks = [part for part in context if isinstance(part, str) and part.strip()]
    else:
        stripped = (context or "").strip()
        if not stripped:
            return "", [], False
        chunks = [part for part in stripped.split(CHUNK_SEPARATOR) if part.strip()]
    if not chunks:
        return "", [], False

    if len(chunks[0]) > max_chars:
        return (
            "",
            [
                (
                    f"{agent_name} stopped: the most relevant code chunk ({len(chunks[0])} chars) "
                    f"exceeds the {max_chars}-char limit. Please narrow your prompt to a specific function."
                )
            ],
            True,
        )

    kept: list[str] = []
    total = 0
    for chunk in chunks:
        addition = len(chunk) if not kept else len(CHUNK_SEPARATOR) + len(chunk)
        if total + addition > max_chars:
            break
        kept.append(chunk)
        total += addition

    limitations: list[str] = []
    if len(kept) < len(chunks):
        limitations.append(
            f"{agent_name} evaluated the top {len(kept)} of {len(chunks)} complete code chunks "
            f"to stay within the {max_chars}-char limit."
        )
    return CHUNK_SEPARATOR.join(kept), limitations, False
