import json
from typing import Any
from uuid import uuid4

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.schemas import FindingItem, FindingsOutput
from app.gateway.gateway import invoke_chat

MAX_STATIC_FINDINGS = 10


def _format_static_findings(state: dict[str, Any]) -> tuple[str, list[str]]:
    static = [
        f for f in (state.get("findings") or [])
        if isinstance(f, dict) and f.get("category") == "static_finding"
    ]
    if not static:
        return "", []
    limitations: list[str] = []
    if len(static) > MAX_STATIC_FINDINGS:
        limitations.append(
            f"Bug detection evaluated the first {MAX_STATIC_FINDINGS} of {len(static)} static findings."
        )
    return f"\n\nStatic Analysis Findings:\n{json.dumps(static[:MAX_STATIC_FINDINGS], indent=2)}", limitations


async def bug_detection_node(state: dict[str, Any]) -> dict[str, Any]:
    context = str(state.get("retrieved_context_summary") or "").strip()
    if not context:
        return {"findings": [], "execution_limitations": ["No code context retrieved for bug detection."]}

    static_block, limitations = _format_static_findings(state)
    messages = [
        SystemMessage(
            content=(
                "You are DevPilot's Bug Detection Agent. Identify concrete logic bugs, edge cases, "
                "and failure conditions based strictly on the provided code context and any static analysis findings."
            )
        ),
        HumanMessage(content=f"Request: {state.get('user_request', '')}\n\nCode Context:\n{context}{static_block}"),
    ]
    output, _ = await invoke_chat(messages, role_tier="reasoning", schema=FindingsOutput)
    items = [
        FindingItem(
            id=str(uuid4()),
            category="llm_hypothesis",
            severity=f.severity,
            title=f.title,
            file_path=f.file_path,
            line_start=f.line_start,
            source_tool="bug_detection_agent",
            rule_id=f.rule_id,
            evidence=f.evidence,
            evidence_verified=False,
            suggested_fix=f.suggested_fix,
        ).model_dump()
        for f in output.findings
    ]
    out: dict[str, Any] = {"findings": items}
    if limitations:
        out["execution_limitations"] = limitations
    return out
