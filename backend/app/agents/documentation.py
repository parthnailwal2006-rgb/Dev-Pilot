from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.schemas import PatchOutput
from app.gateway.gateway import invoke_chat


async def documentation_node(state: dict[str, Any]) -> dict[str, Any]:
    context = str(state.get("retrieved_context_summary") or "")
    limitations: list[str] = []
    if len(context) > 4000:
        limitations.append(
            f"Documentation agent truncated code context from {len(context)} to 4000 characters."
        )
    messages = [
        SystemMessage(
            content=(
                "You are DevPilot's Documentation Agent. Produce a concise unified diff updating "
                "README or technical docs. Set status='no_changes' if no doc update is needed."
            )
        ),
        HumanMessage(
            content=f"Request: {state.get('user_request', '')}\n\nSummary:\n{context[:4000]}"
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
    out = {"doc_patch_diff": diff, "doc_patch_status": "patch_generated"}
    if limitations:
        out["execution_limitations"] = limitations
    return out
