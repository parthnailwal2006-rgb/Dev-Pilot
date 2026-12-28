import operator
from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class DevPilotState(TypedDict, total=False):
    run_id: str
    thread_id: str
    user_id: str
    repo_id: str
    github_repo_id: int | None
    full_name: str
    default_branch: str
    commit_sha: str
    user_request: str
    messages: Annotated[list[AnyMessage], add_messages]
    search_query: str | None
    include_docs: bool
    run_concolic: bool
    task_plan: list[dict]
    retrieved_chunk_ids: list[str]
    retrieved_chunks: list[str]
    retrieved_context_summary: str
    findings: Annotated[list[dict], operator.add]
    test_summary: dict
    concolic_summary: dict
    verification_status: Literal["verified", "failed", "incomplete", "not_run"]
    final_report: dict
    proposed_patch_diff: str
    proposed_patch_status: Literal["patch_generated", "no_changes", "generation_failed"]
    doc_patch_diff: str
    doc_patch_status: Literal["patch_generated", "no_changes", "generation_failed"]
    execution_limitations: Annotated[list[str], operator.add]
    remaining_risks: Annotated[list[str], operator.add]
    # Separate consent states for the 2-step HITL flow
    doc_pr_consent: Literal["not_needed", "pending", "approved", "rejected"]
    pr_approval_status: Literal["not_requested", "pending", "approved", "rejected"]
    cancelled: bool
    pr_url: str | None
    gateway_meta: dict
    errors: Annotated[list[dict], operator.add]
