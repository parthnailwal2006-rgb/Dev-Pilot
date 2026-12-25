from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.schemas import PatchOutput
from app.gateway.gateway import invoke_chat


async def documentation_node(state: dict[str, Any]) -> dict[str, Any]:
    messages = [
        SystemMessage(
            content=(
                "You are DevPilot's Documentation Agent. Produce a concise unified diff updating "
                "README or technical docs. Set status='no_changes' if no doc update is needed."
            )
        ),
        HumanMessage(
            content=f"Request: {state['user_request']}\n\nSummary:\n{str(state.get('retrieved_context_summary') or '')[:4000]}"
        ),
    ]
    patch, _ = await invoke_chat(messages, role_tier="fast", schema=PatchOutput)
    diff = (patch.unified_diff or "").strip()
    if not diff:
        status = "no_changes" if patch.status != "generation_failed" else "generation_failed"
        return {"doc_patch_diff": "", "doc_patch_status": status}
    if "--- " not in diff or "+++ " not in diff:
        return {
            "doc_patch_diff": "",
            "doc_patch_status": "generation_failed",
            "execution_limitations": ["Documentation agent returned invalid diff format; patch discarded."],
        }
    return {"doc_patch_diff": diff, "doc_patch_status": "patch_generated"}
