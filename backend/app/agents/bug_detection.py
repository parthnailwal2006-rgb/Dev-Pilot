from typing import Any
from uuid import uuid4

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.schemas import FindingItem, FindingsOutput
from app.gateway.gateway import invoke_chat


async def bug_detection_node(state: dict[str, Any]) -> dict[str, Any]:
    context = str(state.get("retrieved_context_summary") or "").strip()
    if not context:
        return {"findings": [], "execution_limitations": ["No code context retrieved for bug detection."]}

    messages = [
        SystemMessage(
            content=(
                "You are DevPilot's Bug Detection Agent. Identify concrete logic bugs, edge cases, "
                "and failure conditions based strictly on the provided code context."
            )
        ),
        HumanMessage(content=f"Request: {state['user_request']}\n\nCode Context:\n{context}"),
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
    return {"findings": items}
