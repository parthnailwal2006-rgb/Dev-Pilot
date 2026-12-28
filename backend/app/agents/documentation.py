from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.context_packing import pack_context_chunks
from app.agents.schemas import PatchOutput
from app.core.errors import AppError
from app.gateway.gateway import invoke_chat
from app.mcp.patch_applier import parse_unified_diff

MAX_DOC_CONTEXT_CHARS = 4000
MAX_DOC_PATCH_CHARS = 3000


async def documentation_node(state: dict[str, Any]) -> dict[str, Any]:
    raw_chunks = state.get("retrieved_chunks")
    raw_context: str | list[str] = (
        raw_chunks if isinstance(raw_chunks, list) and raw_chunks else str(state.get("retrieved_context_summary") or "")
    )
    packed_context, limitations, too_large = pack_context_chunks(
        raw_context,
        max_chars=MAX_DOC_CONTEXT_CHARS,
        agent_name="Documentation agent",
    )
    if too_large:
        return {
            "doc_patch_diff": "",
            "doc_patch_status": "no_changes",
            "execution_limitations": limitations,
        }

    patch_diff = str(state.get("proposed_patch_diff") or "").strip()
    patch_block = ""
    if patch_diff:
        if len(patch_diff) > MAX_DOC_PATCH_CHARS:
            limitations.append(
                f"Documentation agent truncated proposed patch diff from {len(patch_diff)} to {MAX_DOC_PATCH_CHARS} characters."
            )
            patch_diff = patch_diff[:MAX_DOC_PATCH_CHARS]
        patch_block = f"\n\nApproved/Proposed Code Patch:\n{patch_diff}"

    messages = [
        SystemMessage(
            content=(
                "You are DevPilot's Documentation Agent. Produce a concise unified diff updating "
                "README or technical docs to reflect the request and any code patch. "
                "Set status='no_changes' if no doc update is needed."
            )
        ),
        HumanMessage(
            content=f"Request: {state.get('user_request', '')}\n\nSummary:\n{packed_context}{patch_block}"
        ),
    ]
    patch, _ = await invoke_chat(messages, role_tier="fast", schema=PatchOutput)
    diff = (patch.unified_diff or "").strip()
    if not diff:
        status = "no_changes" if patch.status != "generation_failed" else "generation_failed"
        out: dict[str, Any] = {"doc_patch_diff": "", "doc_patch_status": status}
        if limitations:
            out["execution_limitations"] = limitations
        return out
    if "--- " not in diff or "+++ " not in diff:
        limitations.append("Documentation agent returned invalid diff format; patch discarded.")
        return {
            "doc_patch_diff": "",
            "doc_patch_status": "generation_failed",
            "execution_limitations": limitations,
        }
    try:
        parsed_doc_patches = parse_unified_diff(diff)
    except AppError:
        limitations.append("Documentation agent returned unparseable unified diff; doc patch discarded.")
        return {
            "doc_patch_diff": "",
            "doc_patch_status": "generation_failed",
            "execution_limitations": limitations,
        }
    if not parsed_doc_patches:
        limitations.append("Documentation agent returned empty unified diff; doc patch discarded.")
        return {
            "doc_patch_diff": "",
            "doc_patch_status": "generation_failed",
            "execution_limitations": limitations,
        }
    full_code_diff = str(state.get("proposed_patch_diff") or "").strip()
    if full_code_diff:
        try:
            code_paths = {p.file_path for p in parse_unified_diff(full_code_diff)}
        except AppError:
            code_paths = set()
        overlapping = sorted({p.file_path for p in parsed_doc_patches} & code_paths)
        if overlapping:
            limitations.append(
                "Documentation agent patch overlapped proposed code patch paths "
                f"({', '.join(overlapping)}); doc patch discarded to avoid duplicate patch conflict."
            )
            return {
                "doc_patch_diff": "",
                "doc_patch_status": "no_changes",
                "execution_limitations": limitations,
            }
    out = {"doc_patch_diff": diff, "doc_patch_status": "patch_generated"}
    if limitations:
        out["execution_limitations"] = limitations
    return out
