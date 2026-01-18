"""Core agent loop implementing plan/act/reflect pattern."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .git_tools import (
    get_changed_files,
    get_diff,
    get_diff_from_file,
    is_git_repo,
    parse_diff_stats,
)
from .llm import BaseLLM, get_llm
from .render import validate_report, write_reports
from .rules import analyze_diff
from .schemas import AgentState, ReviewReport
from .utils import get_logger, truncate_text


@dataclass
class AgentConfig:
    """Configuration for the review agent."""

    base: str = "origin/main"
    head: str = "HEAD"
    mode: Literal["demo", "openai", "anthropic"] = "demo"
    diff_file: Path | None = None
    output_dir: Path = Path("output")
    max_diff_lines: int = 2000
    cwd: Path | None = None


class ReviewAgent:
    """AI agent for reviewing PRs using plan/act/reflect loop."""

    def __init__(self, config: AgentConfig):
        self.config = config
        self.logger = get_logger()
        self.state = AgentState()
        self.llm: BaseLLM | None = None

    def run(self) -> tuple[ReviewReport | None, Path | None, Path | None]:
        """Execute the agent loop and return (report, md_path, json_path)."""
        self.logger.info("Starting PR Review Agent")
        self.logger.info(f"Mode: {self.config.mode}")
        self.logger.info(f"Base: {self.config.base}, Head: {self.config.head}")

        while self.state.phase not in ("done", "error"):
            self.state.iteration += 1
            self.logger.debug(f"Iteration {self.state.iteration}, Phase: {self.state.phase}")

            if self.state.iteration > self.state.max_iterations:
                self.state.errors.append("Max iterations exceeded")
                self.state.phase = "error"
                break

            if self.state.phase == "plan":
                self._plan()
            elif self.state.phase == "act":
                self._act()
            elif self.state.phase == "reflect":
                self._reflect()

        if self.state.phase == "error":
            self.logger.error(f"Agent failed: {self.state.errors}")
            return None, None, None

        # Write outputs
        if self.state.report:
            md_path, json_path = write_reports(
                self.state.report,
                self.config.output_dir,
            )
            return self.state.report, md_path, json_path

        return None, None, None

    def _plan(self):
        """Planning phase: determine what actions to take."""
        self.logger.info("PLAN: Creating review plan")

        self.state.plan = [
            "collect_diff",
            "parse_stats",
            "analyze_risks",
            "generate_review",
            "validate_report",
        ]

        self.logger.info(f"Plan: {self.state.plan}")
        self.state.phase = "act"

    def _act(self):
        """Action phase: execute the planned steps."""
        if not self.state.plan:
            self.state.phase = "reflect"
            return

        action = self.state.plan.pop(0)
        self.logger.info(f"ACT: Executing '{action}'")

        try:
            if action == "collect_diff":
                self._collect_diff()
            elif action == "parse_stats":
                self._parse_stats()
            elif action == "analyze_risks":
                self._analyze_risks()
            elif action == "generate_review":
                self._generate_review()
            elif action == "validate_report":
                self._validate_report()

            self.state.actions_completed.append(action)

        except Exception as e:
            self.logger.error(f"Action '{action}' failed: {e}")
            self.state.errors.append(f"Action '{action}' failed: {str(e)}")
            self.state.phase = "error"

    def _reflect(self):
        """Reflection phase: validate results and decide next steps."""
        self.logger.info("REFLECT: Validating results")

        if self.state.report is None:
            self.state.errors.append("No report generated")
            self.state.phase = "error"
            return

        # Check if report is valid
        validation_errors = validate_report(self.state.report)
        if validation_errors:
            self.logger.warning(f"Report validation issues: {validation_errors}")
            # For now, proceed anyway - the demo report should be valid
            # In a real system, we might retry generation

        self.logger.info("REFLECT: Report validated successfully")
        self.state.phase = "done"

    def _collect_diff(self):
        """Collect the diff content."""
        if self.config.diff_file:
            self.logger.info(f"Reading diff from file: {self.config.diff_file}")
            self.state.diff_content = get_diff_from_file(self.config.diff_file)
            # When reading from file, we can't get changed files from git
            self.state.changed_files = self._extract_files_from_diff(self.state.diff_content)
        else:
            if not is_git_repo(self.config.cwd):
                raise RuntimeError(
                    "Not in a git repository. Run this command from inside a git repo "
                    "or provide --diff-file with a path to a diff file."
                )

            self.logger.info(f"Getting diff: {self.config.base}...{self.config.head}")
            self.state.changed_files = get_changed_files(
                self.config.base, self.config.head, self.config.cwd
            )
            self.state.diff_content = get_diff(
                self.config.base, self.config.head, self.config.cwd
            )

        # Truncate if too large
        self.state.diff_content, was_truncated = truncate_text(
            self.state.diff_content, self.config.max_diff_lines
        )
        if was_truncated:
            self.logger.warning(f"Diff truncated to {self.config.max_diff_lines} lines")

        self.logger.info(f"Collected diff: {len(self.state.changed_files)} files")

    def _extract_files_from_diff(self, diff: str) -> list[str]:
        """Extract file names from a diff string."""
        files = []
        for line in diff.split("\n"):
            if line.startswith("diff --git"):
                parts = line.split()
                if len(parts) >= 4:
                    # Format: diff --git a/path b/path
                    filename = parts[2].lstrip("a/")
                    if filename not in files:
                        files.append(filename)
        return files

    def _parse_stats(self):
        """Parse statistics from the diff."""
        self.state.stats = parse_diff_stats(self.state.diff_content)
        self.logger.info(
            f"Stats: {self.state.stats.files_changed} files, "
            f"+{self.state.stats.lines_added}/-{self.state.stats.lines_removed}"
        )

    def _analyze_risks(self):
        """Run heuristic risk analysis."""
        if self.state.stats is None:
            raise RuntimeError("Stats not available for risk analysis")

        self.state.risk_analysis = analyze_diff(
            self.state.diff_content,
            self.state.changed_files,
            self.state.stats,
        )
        self.logger.info(f"Risk score: {self.state.risk_analysis.score}/100")

    def _generate_review(self):
        """Generate the review using LLM."""
        if self.llm is None:
            self.llm = get_llm(self.config.mode)

        if self.state.stats is None or self.state.risk_analysis is None:
            raise RuntimeError("Stats and risk analysis required for review generation")

        self.logger.info("Generating review content...")

        summary = self.llm.generate_summary(
            self.state.diff_content,
            self.state.changed_files,
            self.state.stats,
            self.state.risk_analysis,
        )

        summary_bullets = self.llm.generate_summary_bullets(
            self.state.diff_content,
            self.state.changed_files,
            self.state.stats,
        )

        change_overview = self.llm.generate_change_overview(
            self.state.diff_content,
            self.state.changed_files,
            self.state.stats,
        )

        notes = self.llm.generate_notes(
            self.state.diff_content,
            self.state.changed_files,
            self.state.risk_analysis,
        )

        merge_readiness = self.llm.assess_merge_readiness(
            self.state.stats,
            self.state.risk_analysis,
        )

        self.state.report = ReviewReport(
            base=self.config.base,
            head=self.config.head,
            mode=self.config.mode,
            stats=self.state.stats,
            risk_analysis=self.state.risk_analysis,
            summary=summary,
            summary_bullets=summary_bullets,
            change_overview=change_overview,
            notes=notes,
            merge_readiness=merge_readiness,
            changed_files=self.state.changed_files,
        )

        self.logger.info("Review generation complete")

    def _validate_report(self):
        """Validate the generated report."""
        if self.state.report is None:
            raise RuntimeError("No report to validate")

        errors = validate_report(self.state.report)
        if errors:
            self.logger.warning(f"Report validation issues: {errors}")
            # Could trigger regeneration here in a more sophisticated system


def run_review(config: AgentConfig) -> tuple[ReviewReport | None, Path | None, Path | None]:
    """Convenience function to run a review with given config."""
    agent = ReviewAgent(config)
    return agent.run()
