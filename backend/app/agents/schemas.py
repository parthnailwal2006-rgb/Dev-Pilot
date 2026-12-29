from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


class Subtask(BaseModel):
    step: str
    description: str
    target_symbol: str | None = None


class TaskPlanOutput(BaseModel):
    summary: str
    subtasks: list[Subtask] = Field(default_factory=list)
    needs_docs: bool = False
    search_query: str | None = None


class FindingDraft(BaseModel):
    """LLM-facing finding schema (excludes server-owned id/category/source_tool/verification flags)."""

    severity: Literal["critical", "high", "medium", "low", "info"] = "medium"
    title: str
    file_path: str
    line_start: int | None = None
    rule_id: str | None = None
    evidence: str
    suggested_fix: str | None = None


class FindingsOutput(BaseModel):
    findings: list[FindingDraft] = Field(default_factory=list)


class FindingItem(BaseModel):
    """Canonical stored finding with server-generated ID and honest provenance fields."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    category: Literal["verified_failure", "static_finding", "llm_hypothesis"] = "llm_hypothesis"
    severity: Literal["critical", "high", "medium", "low", "info"] = "medium"
    title: str
    file_path: str
    line_start: int | None = None
    source_tool: str
    rule_id: str | None = None
    evidence: str
    evidence_verified: bool = False
    suggested_fix: str | None = None


class FileEdit(BaseModel):
    """Exact search-and-replace edit used to build deterministic unified diffs."""

    file_path: str
    old_code: str
    new_code: str


class PatchOutput(BaseModel):
    status: Literal["patch_generated", "no_changes", "generation_failed"] = "no_changes"
    unified_diff: str = ""
    edits: list[FileEdit] = Field(default_factory=list)
    summary: str = ""
