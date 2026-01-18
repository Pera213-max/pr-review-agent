"""LLM interface for generating review content."""

import os
from abc import ABC, abstractmethod
from typing import Literal

from .schemas import DiffStats, MergeReadiness, RiskAnalysis
from .utils import get_logger


class BaseLLM(ABC):
    """Base class for LLM providers."""

    @abstractmethod
    def generate_summary(
        self,
        diff: str,
        files: list[str],
        stats: DiffStats,
        risk: RiskAnalysis,
    ) -> str:
        """Generate executive summary."""
        pass

    @abstractmethod
    def generate_summary_bullets(
        self,
        diff: str,
        files: list[str],
        stats: DiffStats,
    ) -> list[str]:
        """Generate key points as bullets."""
        pass

    @abstractmethod
    def generate_change_overview(
        self,
        diff: str,
        files: list[str],
        stats: DiffStats,
    ) -> str:
        """Generate detailed change overview."""
        pass

    @abstractmethod
    def generate_notes(
        self,
        diff: str,
        files: list[str],
        risk: RiskAnalysis,
    ) -> str:
        """Generate style and maintainability notes."""
        pass

    @abstractmethod
    def assess_merge_readiness(
        self,
        stats: DiffStats,
        risk: RiskAnalysis,
    ) -> MergeReadiness:
        """Assess if the PR is ready to merge."""
        pass


class DemoLLM(BaseLLM):
    """Demo LLM that generates reviews using templates and heuristics."""

    def generate_summary(
        self,
        diff: str,
        files: list[str],
        stats: DiffStats,
        risk: RiskAnalysis,
    ) -> str:
        """Generate a template-based summary."""
        # Determine change type based on files
        change_types = []
        if any("test" in f.lower() for f in files):
            change_types.append("testing improvements")
        if any(f.endswith((".md", ".rst", ".txt")) for f in files):
            change_types.append("documentation updates")
        if any(f.endswith((".json", ".yaml", ".yml", ".toml")) for f in files):
            change_types.append("configuration changes")
        if any(f.endswith((".py", ".js", ".ts", ".go", ".rs")) for f in files):
            change_types.append("code modifications")

        if not change_types:
            change_types = ["general changes"]

        change_desc = ", ".join(change_types)

        # Determine size description
        if stats.total_changes < 50:
            size = "small"
        elif stats.total_changes < 200:
            size = "moderate"
        elif stats.total_changes < 500:
            size = "substantial"
        else:
            size = "large"

        # Build summary
        summary = f"This is a {size} PR containing {change_desc}. "
        summary += f"It modifies {stats.files_changed} file(s) with "
        summary += f"{stats.lines_added} additions and {stats.lines_removed} deletions. "

        if risk.score > 60:
            summary += "The changes include several high-risk areas that require careful review. "
        elif risk.score > 30:
            summary += "Some areas warrant additional attention during review. "
        else:
            summary += "The changes appear to be relatively low-risk. "

        if risk.suggested_tests:
            summary += "Consider adding tests to ensure the changes work as expected."

        return summary

    def generate_summary_bullets(
        self,
        diff: str,
        files: list[str],
        stats: DiffStats,
    ) -> list[str]:
        """Generate key points as bullets."""
        bullets = []

        # File-based bullets
        py_files = [f for f in files if f.endswith(".py")]
        js_files = [f for f in files if f.endswith((".js", ".ts", ".jsx", ".tsx"))]
        config_files = [f for f in files if f.endswith((".json", ".yaml", ".yml", ".toml"))]
        doc_files = [f for f in files if f.endswith((".md", ".rst", ".txt"))]

        if py_files:
            bullets.append(f"Modified {len(py_files)} Python file(s)")
        if js_files:
            bullets.append(f"Modified {len(js_files)} JavaScript/TypeScript file(s)")
        if config_files:
            bullets.append(f"Updated {len(config_files)} configuration file(s)")
        if doc_files:
            bullets.append(f"Updated {len(doc_files)} documentation file(s)")

        # Stats-based bullets
        if stats.lines_added > stats.lines_removed * 2:
            bullets.append("Primarily adds new code")
        elif stats.lines_removed > stats.lines_added * 2:
            bullets.append("Primarily removes/refactors code")
        elif stats.lines_added > 0 and stats.lines_removed > 0:
            bullets.append("Mix of additions and modifications")

        # Ensure at least some bullets
        if not bullets:
            bullets.append(f"Changes span {stats.files_changed} file(s)")
            bullets.append(f"Net change: {stats.lines_added - stats.lines_removed:+d} lines")

        return bullets[:5]  # Max 5 bullets

    def generate_change_overview(
        self,
        diff: str,
        files: list[str],
        stats: DiffStats,
    ) -> str:
        """Generate detailed change overview."""
        lines = []

        lines.append(f"**Files Changed:** {stats.files_changed}")
        lines.append(f"**Lines Added:** {stats.lines_added}")
        lines.append(f"**Lines Removed:** {stats.lines_removed}")
        lines.append("")

        if files:
            lines.append("**Modified Files:**")
            for f in files[:15]:  # Show max 15 files
                lines.append(f"- `{f}`")
            if len(files) > 15:
                lines.append(f"- ... and {len(files) - 15} more files")

        return "\n".join(lines)

    def generate_notes(
        self,
        diff: str,
        files: list[str],
        risk: RiskAnalysis,
    ) -> str:
        """Generate style and maintainability notes."""
        notes = []

        # Check for common patterns in diff
        if "TODO" in diff or "FIXME" in diff:
            notes.append("- Contains TODO/FIXME comments that may need follow-up")

        if "print(" in diff or "console.log" in diff:
            notes.append("- Contains debug print statements - consider removing before merge")

        if "# type: ignore" in diff or "// @ts-ignore" in diff:
            notes.append("- Contains type ignore comments - review if these are necessary")

        if len(files) > 10:
            notes.append("- Large number of files changed - consider if this can be split")

        if risk.score > 50:
            notes.append("- High risk score - recommend thorough review")

        if not any("test" in f.lower() for f in files):
            notes.append("- No test files modified - consider adding test coverage")

        # Default note if none found
        if not notes:
            notes.append("- No significant style or maintainability concerns detected")

        return "\n".join(notes)

    def assess_merge_readiness(
        self,
        stats: DiffStats,
        risk: RiskAnalysis,
    ) -> MergeReadiness:
        """Assess merge readiness based on heuristics."""
        blockers = []

        # Check for blocking issues
        if risk.score >= 80:
            blockers.append("High risk score indicates potential issues")

        # Check for secrets
        secret_risks = [r for r in risk.risks if "secret" in r.lower() or "key" in r.lower() or "token" in r.lower()]
        if secret_risks:
            blockers.append("Potential secrets detected in code")

        # Determine readiness
        if blockers:
            return MergeReadiness(
                ready=False,
                reason="Blocking issues found that should be addressed before merge",
                blockers=blockers,
            )

        if risk.score >= 50:
            return MergeReadiness(
                ready=True,
                reason="Can merge with caution - recommend careful review of flagged areas",
                blockers=[],
            )

        return MergeReadiness(
            ready=True,
            reason="Changes look good and can be merged",
            blockers=[],
        )


class OpenAILLM(BaseLLM):
    """LLM using OpenAI API."""

    def __init__(self):
        try:
            from openai import OpenAI
            self.client = OpenAI()
            self.model = "gpt-4o-mini"
        except ImportError as e:
            raise ImportError("openai package not installed. Install with: pip install openai") from e

    def _call(self, prompt: str) -> str:
        """Make an API call."""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1000,
        )
        return response.choices[0].message.content or ""

    def generate_summary(self, diff: str, files: list[str], stats: DiffStats, risk: RiskAnalysis) -> str:
        prompt = f"""Analyze this git diff and provide a concise executive summary (2-3 sentences).

Files changed: {', '.join(files[:10])}
Stats: {stats.files_changed} files, +{stats.lines_added}/-{stats.lines_removed} lines
Risk score: {risk.score}/100

Diff (truncated):
{diff[:3000]}

Provide only the summary, no formatting."""
        return self._call(prompt)

    def generate_summary_bullets(self, diff: str, files: list[str], stats: DiffStats) -> list[str]:
        prompt = f"""List 3-5 key points about this PR as bullet points.

Files: {', '.join(files[:10])}
Stats: +{stats.lines_added}/-{stats.lines_removed} lines

Diff (truncated):
{diff[:3000]}

Return only bullet points, one per line, starting with -"""
        result = self._call(prompt)
        return [line.strip().lstrip("- ") for line in result.split("\n") if line.strip()][:5]

    def generate_change_overview(self, diff: str, files: list[str], stats: DiffStats) -> str:
        prompt = f"""Provide a technical overview of the changes in this PR.

Files changed ({stats.files_changed}):
{chr(10).join('- ' + f for f in files[:15])}

Stats: +{stats.lines_added}/-{stats.lines_removed} lines

Diff (truncated):
{diff[:3000]}

Be specific about what changed in each area."""
        return self._call(prompt)

    def generate_notes(self, diff: str, files: list[str], risk: RiskAnalysis) -> str:
        prompt = f"""Review this diff for code quality, style, and maintainability concerns.

Identified risks: {', '.join(risk.risks[:5]) if risk.risks else 'None'}

Diff (truncated):
{diff[:3000]}

List any style or maintainability observations as bullet points."""
        return self._call(prompt)

    def assess_merge_readiness(self, stats: DiffStats, risk: RiskAnalysis) -> MergeReadiness:
        # Use heuristics for merge readiness since it's structured
        return DemoLLM().assess_merge_readiness(stats, risk)


class AnthropicLLM(BaseLLM):
    """LLM using Anthropic API."""

    def __init__(self):
        try:
            from anthropic import Anthropic
            self.client = Anthropic()
            self.model = "claude-3-5-sonnet-20241022"
        except ImportError as e:
            raise ImportError("anthropic package not installed. Install with: pip install anthropic") from e

    def _call(self, prompt: str) -> str:
        """Make an API call."""
        response = self.client.messages.create(
            model=self.model,
            max_tokens=1000,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text if response.content else ""

    def generate_summary(self, diff: str, files: list[str], stats: DiffStats, risk: RiskAnalysis) -> str:
        prompt = f"""Analyze this git diff and provide a concise executive summary (2-3 sentences).

Files changed: {', '.join(files[:10])}
Stats: {stats.files_changed} files, +{stats.lines_added}/-{stats.lines_removed} lines
Risk score: {risk.score}/100

Diff (truncated):
{diff[:3000]}

Provide only the summary, no formatting."""
        return self._call(prompt)

    def generate_summary_bullets(self, diff: str, files: list[str], stats: DiffStats) -> list[str]:
        prompt = f"""List 3-5 key points about this PR as bullet points.

Files: {', '.join(files[:10])}
Stats: +{stats.lines_added}/-{stats.lines_removed} lines

Diff (truncated):
{diff[:3000]}

Return only bullet points, one per line, starting with -"""
        result = self._call(prompt)
        return [line.strip().lstrip("- ") for line in result.split("\n") if line.strip()][:5]

    def generate_change_overview(self, diff: str, files: list[str], stats: DiffStats) -> str:
        prompt = f"""Provide a technical overview of the changes in this PR.

Files changed ({stats.files_changed}):
{chr(10).join('- ' + f for f in files[:15])}

Stats: +{stats.lines_added}/-{stats.lines_removed} lines

Diff (truncated):
{diff[:3000]}

Be specific about what changed in each area."""
        return self._call(prompt)

    def generate_notes(self, diff: str, files: list[str], risk: RiskAnalysis) -> str:
        prompt = f"""Review this diff for code quality, style, and maintainability concerns.

Identified risks: {', '.join(risk.risks[:5]) if risk.risks else 'None'}

Diff (truncated):
{diff[:3000]}

List any style or maintainability observations as bullet points."""
        return self._call(prompt)

    def assess_merge_readiness(self, stats: DiffStats, risk: RiskAnalysis) -> MergeReadiness:
        # Use heuristics for merge readiness since it's structured
        return DemoLLM().assess_merge_readiness(stats, risk)


def get_llm(mode: Literal["demo", "openai", "anthropic"]) -> BaseLLM:
    """Get the appropriate LLM based on mode and available API keys."""
    logger = get_logger()

    if mode == "demo":
        logger.info("Using DemoLLM (template-based generation)")
        return DemoLLM()

    if mode == "openai":
        if not os.environ.get("OPENAI_API_KEY"):
            logger.warning("OPENAI_API_KEY not set, falling back to DemoLLM")
            return DemoLLM()
        try:
            logger.info("Using OpenAI API")
            return OpenAILLM()
        except ImportError as e:
            logger.warning(f"OpenAI not available: {e}, falling back to DemoLLM")
            return DemoLLM()

    if mode == "anthropic":
        if not os.environ.get("ANTHROPIC_API_KEY"):
            logger.warning("ANTHROPIC_API_KEY not set, falling back to DemoLLM")
            return DemoLLM()
        try:
            logger.info("Using Anthropic API")
            return AnthropicLLM()
        except ImportError as e:
            logger.warning(f"Anthropic not available: {e}, falling back to DemoLLM")
            return DemoLLM()

    logger.warning(f"Unknown mode '{mode}', using DemoLLM")
    return DemoLLM()
