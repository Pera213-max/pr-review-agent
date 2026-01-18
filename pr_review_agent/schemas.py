"""Pydantic schemas for PR review data structures."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class DiffStats(BaseModel):
    """Statistics about the diff."""

    files_changed: int = Field(ge=0, description="Number of files changed")
    lines_added: int = Field(ge=0, description="Number of lines added")
    lines_removed: int = Field(ge=0, description="Number of lines removed")

    @property
    def total_changes(self) -> int:
        return self.lines_added + self.lines_removed


class RiskAnalysis(BaseModel):
    """Risk analysis results from heuristic checks."""

    score: int = Field(ge=0, le=100, description="Overall risk score 0-100")
    risks: list[str] = Field(default_factory=list, description="Identified risks")
    hotspots: list[str] = Field(default_factory=list, description="Files needing careful review")
    suggested_tests: list[str] = Field(default_factory=list, description="Recommended tests to add")


class MergeReadiness(BaseModel):
    """Assessment of whether the PR is ready to merge."""

    ready: bool = Field(description="Whether the PR is recommended for merge")
    reason: str = Field(description="Explanation of the assessment")
    blockers: list[str] = Field(default_factory=list, description="Issues blocking merge")


class ReviewReport(BaseModel):
    """Complete PR review report."""

    timestamp: datetime = Field(default_factory=datetime.now)
    base: str = Field(description="Base ref for comparison")
    head: str = Field(description="Head ref being reviewed")
    mode: Literal["demo", "openai", "anthropic"] = Field(default="demo")

    stats: DiffStats
    risk_analysis: RiskAnalysis

    summary: str = Field(description="Executive summary of the changes")
    summary_bullets: list[str] = Field(description="Key points as bullet list")
    change_overview: str = Field(description="Detailed overview of what changed")
    notes: str = Field(description="Style and maintainability observations")

    merge_readiness: MergeReadiness

    changed_files: list[str] = Field(default_factory=list, description="List of changed files")

    def model_dump_json_pretty(self) -> str:
        """Return pretty-printed JSON."""
        return self.model_dump_json(indent=2)


class AgentState(BaseModel):
    """Internal state for the agent loop."""

    phase: Literal["plan", "act", "reflect", "done", "error"] = "plan"
    plan: list[str] = Field(default_factory=list)
    actions_completed: list[str] = Field(default_factory=list)
    diff_content: str = ""
    changed_files: list[str] = Field(default_factory=list)
    stats: DiffStats | None = None
    risk_analysis: RiskAnalysis | None = None
    report: ReviewReport | None = None
    errors: list[str] = Field(default_factory=list)
    iteration: int = 0
    max_iterations: int = 10
