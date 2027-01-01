import logging
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.agents.context_packing import pack_context_chunks
from app.agents.schemas import PatchOutput
from app.core.errors import AppError
from app.gateway.gateway import invoke_chat
from app.mcp.patch_applier import parse_unified_diff

logger = logging.getLogger("devpilot.documentation")

MAX_DOC_CONTEXT_CHARS = 4000
MAX_DOC_PATCH_CHARS = 3000
MAX_DOC_FINDINGS = 15


def _build_new_file_unified_diff(rel_path: str, content: str) -> str:
    """Build a strict unified diff creating a brand-new file (every line prefixed with '+')."""
    lines = content.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    # Drop single trailing empty split created by EOF newline so line count stays exact.
    if lines and lines[-1] == "":
        lines.pop()
    if not lines:
        return ""
    body = [f"+{line}" for line in lines]
    return "\n".join(
        [
            "--- /dev/null",
            f"+++ b/{rel_path}",
            f"@@ -0,0 +1,{len(body)} @@",
            *body,
            "",
        ]
    )


def _format_findings_section(title: str, items: list[dict[str, Any]]) -> list[str]:
    if not items:
        return []
    lines = [f"### {title}"]
    for item in items[:MAX_DOC_FINDINGS]:
        sev = str(item.get("severity") or "info").upper()
        name = str(item.get("title") or "Finding").strip()
        fp = str(item.get("file_path") or "").strip()
        line_no = item.get("line_start")
        loc = f" (`{fp}:{line_no}`)" if fp and line_no else (f" (`{fp}`)" if fp else "")
        lines.append(f"- **[{sev}]** {name}{loc}")
        ev = str(item.get("evidence") or "").strip().splitlines()
        if ev:
            preview = " ".join(part.strip() for part in ev[:2])[:220]
            if preview:
                safe_preview = preview.replace("`", "'")
                lines.append(f"  - Evidence: `{safe_preview}`")
    lines.append("")
    return lines


def _build_change_summary_doc_diff(state: dict[str, Any], code_diff: str) -> tuple[str, str]:
    """Generate a guaranteed Markdown summary doc diff stating what was found and changed."""
    raw_run_id = str(state.get("run_id") or "").strip()
    short_id = "".join(ch for ch in raw_run_id[:8] if ch.isalnum()) or "summary"
    doc_path = f"docs/devpilot-run-{short_id}.md"

    request = str(state.get("user_request") or "Automated analysis and code fix.").strip()
    changed_files: list[str] = []
    try:
        changed_files = sorted({p.file_path for p in parse_unified_diff(code_diff)})
    except AppError:
        changed_files = []

    raw_findings = state.get("findings") or []
    verified = [f for f in raw_findings if isinstance(f, dict) and f.get("category") == "verified_failure"]
    static = [f for f in raw_findings if isinstance(f, dict) and f.get("category") == "static_finding"]
    hypotheses = [
        f
        for f in raw_findings
        if isinstance(f, dict) and f.get("category") not in ("verified_failure", "static_finding")
    ]
    report = state.get("final_report")
    if not raw_findings and isinstance(report, dict):
        verified = list(report.get("verified_failures") or [])
        static = list(report.get("static_findings") or [])
        hypotheses = list(report.get("llm_hypotheses") or [])

    test_summary = state.get("test_summary") or (report.get("test_summary") if isinstance(report, dict) else None) or {}
    limitations = list(
        dict.fromkeys(
            str(x).strip()
            for x in (state.get("execution_limitations") or [])
            if str(x).strip()
        )
    )

    md: list[str] = [
        f"# DevPilot AI Change Summary (`{short_id}`)",
        "",
        "## Request",
        request,
        "",
        "## What Was Found",
    ]
    found_sections = (
        _format_findings_section("Verified Test Failures", verified)
        + _format_findings_section("Static Analysis Findings", static)
        + _format_findings_section("Potential Risks / Hypotheses", hypotheses)
    )
    if found_sections:
        md.extend(found_sections)
    else:
        md.extend(["- No structured findings were recorded.", ""])

    md.append("## What Changed")
    if changed_files:
        for path in changed_files:
            md.append(f"- `{path}`")
    else:
        md.append("- Code patch included in this pull request.")
    md.extend(
        [
            "",
            "```diff",
            code_diff[:MAX_DOC_PATCH_CHARS].rstrip("\n"),
            "```",
            "",
        ]
    )

    if isinstance(test_summary, dict) and test_summary:
        executed = test_summary.get("executed", 0)
        passed = test_summary.get("passed", 0)
        failed = test_summary.get("failed", 0)
        skipped = test_summary.get("skipped", 0)
        md.extend(
            [
                "## Verification Summary",
                f"- **Status:** {test_summary.get('verification_status', 'not_run')}",
                f"- **Executed:** {executed} (Passed: {passed}, Failed: {failed}, Skipped: {skipped})",
                "",
            ]
        )

    if limitations:
        md.append("## Limitations")
        for note in limitations[:10]:
            md.append(f"- {note}")
        md.append("")

    content = "\n".join(md)
    return doc_path, _build_new_file_unified_diff(doc_path, content)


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

    full_code_diff = str(state.get("proposed_patch_diff") or "").strip("\r\n")
    patch_diff = full_code_diff
    patch_block = ""
    if patch_diff:
        if len(patch_diff) > MAX_DOC_PATCH_CHARS:
            limitations.append(
                f"Documentation agent truncated proposed patch diff from {len(patch_diff)} to {MAX_DOC_PATCH_CHARS} characters."
            )
            patch_diff = patch_diff[:MAX_DOC_PATCH_CHARS]
        patch_block = f"\n\nProposed Code Patch:\n{patch_diff}"

    messages = [
        SystemMessage(
            content=(
                "You are DevPilot's Documentation Agent. Produce a concise unified diff updating "
                "documentation to reflect the request, findings, and code patch. "
                "Set status='no_changes' if no existing doc edit is needed."
            )
        ),
        HumanMessage(
            content=f"Request: {state.get('user_request', '')}\n\nSummary:\n{packed_context}{patch_block}"
        ),
    ]

    llm_diff = ""
    llm_status = "no_changes"
    try:
        patch, _ = await invoke_chat(messages, role_tier="fast", schema=PatchOutput)
        llm_status = "no_changes" if patch.status != "generation_failed" else "generation_failed"
        candidate = (patch.unified_diff or "").strip("\r\n")
        if candidate.strip() and "--- " in candidate and "+++ " in candidate:
            parsed_doc_patches = parse_unified_diff(candidate)
            if parsed_doc_patches:
                code_paths: set[str] = set()
                if full_code_diff.strip():
                    try:
                        code_paths = {p.file_path for p in parse_unified_diff(full_code_diff)}
                    except AppError:
                        code_paths = set()
                overlapping = sorted({p.file_path for p in parsed_doc_patches} & code_paths)
                if overlapping:
                    limitations.append(
                        "Documentation agent patch overlapped proposed code patch paths "
                        f"({', '.join(overlapping)}); falling back to dedicated summary doc."
                    )
                else:
                    llm_diff = candidate
    except AppError as exc:
        logger.warning("Documentation LLM call failed; falling back to summary doc if PR is active: %s", exc.message)
        llm_status = "generation_failed"

    if llm_diff:
        out: dict[str, Any] = {"doc_patch_diff": llm_diff, "doc_patch_status": "patch_generated"}
        if limitations:
            out["execution_limitations"] = limitations
        return out

    # When preparing a PR (code patch exists) and the user requested docs, ALWAYS emit a
    # guaranteed new Markdown summary doc recording what was found and what changed.
    if full_code_diff.strip():
        doc_path, fallback_diff = _build_change_summary_doc_diff(state, full_code_diff)
        if fallback_diff:
            try:
                parsed = parse_unified_diff(fallback_diff)
                if parsed:
                    out = {
                        "doc_patch_diff": fallback_diff,
                        "doc_patch_status": "patch_generated",
                    }
                    if limitations:
                        out["execution_limitations"] = limitations
                    return out
            except AppError as exc:
                logger.warning("Fallback summary doc '%s' failed diff validation: %s", doc_path, exc)

    out = {"doc_patch_diff": "", "doc_patch_status": llm_status}
    if limitations:
        out["execution_limitations"] = limitations
    return out
