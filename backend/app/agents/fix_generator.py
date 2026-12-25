import json
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.schemas import PatchOutput
from app.gateway.gateway import invoke_chat


async def fix_generator_node(state: dict[str, Any]) -> dict[str, Any]:
    """Generate a real unified diff (`proposed_patch_diff`) for actionable findings.

    Uses `role_tier="code"` and returns explicit `proposed_patch_status` so downstream
    HITL approval logic distinguishes "no_changes" from "generation_failed".
    """
    context = str(state.get("retrieved_context_summary") or "").strip()
    findings = state.get("findings") or []
    actionable = [
        f for f in findings
        if isinstance(f, dict) and f.get("severity") in {"critical", "high", "medium", "low"}
    ]
    if not context or not actionable:
        return {"proposed_patch_diff": "", "proposed_patch_status": "no_changes"}

    findings_text = json.dumps(actionable[:10], indent=2)
    messages = [
        SystemMessage(
            content=(
                "You are DevPilot's Code Fix Agent. Produce a minimal, safe unified diff "
                "(`--- a/...`, `+++ b/...`, `@@ ... @@`) that fixes the listed bugs and review findings. "
                "If no safe code fix is possible from the provided context, set status='no_changes' "
                "and return an empty unified_diff."
            )
        ),
        HumanMessage(
            content=f"Request: {state['user_request']}\n\nFindings:\n{findings_text}\n\nCode Context:\n{context[:6000]}"
        ),
    ]
    patch, _ = await invoke_chat(messages, role_tier="code", schema=PatchOutput)
    diff = (patch.unified_diff or "").strip()
    if not diff:
        status = "no_changes" if patch.status != "generation_failed" else "generation_failed"
        return {"proposed_patch_diff": "", "proposed_patch_status": status}
    if "--- " not in diff or "+++ " not in diff:
        return {
            "proposed_patch_diff": "",
            "proposed_patch_status": "generation_failed",
            "execution_limitations": ["Fix generator returned invalid diff format; patch discarded."],
        }
    return {"proposed_patch_diff": diff, "proposed_patch_status": "patch_generated"}
