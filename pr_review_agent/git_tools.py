"""Git tools for extracting diff and file information."""

import subprocess
from dataclasses import dataclass
from pathlib import Path

from .schemas import DiffStats
from .utils import get_logger


@dataclass
class GitResult:
    """Result from a git operation."""

    success: bool
    output: str
    error: str = ""


class GitError(Exception):
    """Raised when a git operation fails."""

    pass


def run_git_command(args: list[str], cwd: Path | None = None) -> GitResult:
    """Run a git command and return the result."""
    logger = get_logger()
    cmd = ["git"] + args
    logger.debug(f"Running: {' '.join(cmd)}")

    try:
        result = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=60,
        )
        return GitResult(
            success=result.returncode == 0,
            output=result.stdout,
            error=result.stderr,
        )
    except subprocess.TimeoutExpired:
        return GitResult(success=False, output="", error="Git command timed out")
    except FileNotFoundError:
        return GitResult(success=False, output="", error="Git is not installed or not in PATH")


def is_git_repo(path: Path | None = None) -> bool:
    """Check if the current directory is a git repository."""
    result = run_git_command(["rev-parse", "--git-dir"], cwd=path)
    return result.success


def get_changed_files(base: str, head: str, cwd: Path | None = None) -> list[str]:
    """Get list of files changed between base and head."""
    logger = get_logger()

    # Try three-dot notation first (changes in head not in base)
    result = run_git_command(["diff", "--name-only", f"{base}...{head}"], cwd=cwd)

    if not result.success:
        # Fall back to two-dot notation
        result = run_git_command(["diff", "--name-only", f"{base}..{head}"], cwd=cwd)

    if not result.success:
        # Try direct comparison
        result = run_git_command(["diff", "--name-only", base, head], cwd=cwd)

    if not result.success:
        logger.warning(f"Failed to get changed files: {result.error}")
        return []

    files = [f.strip() for f in result.output.strip().split("\n") if f.strip()]
    logger.info(f"Found {len(files)} changed files")
    return files


def get_diff(base: str, head: str, cwd: Path | None = None) -> str:
    """Get the diff between base and head."""
    logger = get_logger()

    # Try three-dot notation first
    result = run_git_command(["diff", f"{base}...{head}"], cwd=cwd)

    if not result.success:
        # Fall back to two-dot notation
        result = run_git_command(["diff", f"{base}..{head}"], cwd=cwd)

    if not result.success:
        # Try direct comparison
        result = run_git_command(["diff", base, head], cwd=cwd)

    if not result.success:
        logger.warning(f"Failed to get diff: {result.error}")
        return ""

    logger.info(f"Got diff: {len(result.output)} characters")
    return result.output


def get_diff_from_file(diff_file: Path) -> str:
    """Read a diff from a file."""
    logger = get_logger()
    if not diff_file.exists():
        raise GitError(f"Diff file not found: {diff_file}")

    content = diff_file.read_text(encoding="utf-8")
    logger.info(f"Read diff from file: {len(content)} characters")
    return content


def parse_diff_stats(diff: str) -> DiffStats:
    """Parse diff to extract statistics."""
    lines = diff.split("\n")

    files_seen: set[str] = set()
    lines_added = 0
    lines_removed = 0

    for line in lines:
        if line.startswith("diff --git"):
            # Extract filename from "diff --git a/path b/path"
            parts = line.split()
            if len(parts) >= 4:
                filename = parts[2].lstrip("a/")
                files_seen.add(filename)
        elif line.startswith("+") and not line.startswith("+++"):
            lines_added += 1
        elif line.startswith("-") and not line.startswith("---"):
            lines_removed += 1

    return DiffStats(
        files_changed=len(files_seen),
        lines_added=lines_added,
        lines_removed=lines_removed,
    )


def get_current_branch(cwd: Path | None = None) -> str:
    """Get the current branch name."""
    result = run_git_command(["rev-parse", "--abbrev-ref", "HEAD"], cwd=cwd)
    if result.success:
        return result.output.strip()
    return "unknown"


def get_commit_hash(ref: str = "HEAD", cwd: Path | None = None) -> str:
    """Get the commit hash for a ref."""
    result = run_git_command(["rev-parse", "--short", ref], cwd=cwd)
    if result.success:
        return result.output.strip()
    return ref


def resolve_ref(ref: str, cwd: Path | None = None) -> str:
    """Resolve a ref to its full name, checking if it exists."""
    result = run_git_command(["rev-parse", "--verify", ref], cwd=cwd)
    if result.success:
        return ref
    # Try with origin prefix if not found
    if not ref.startswith("origin/"):
        result = run_git_command(["rev-parse", "--verify", f"origin/{ref}"], cwd=cwd)
        if result.success:
            return f"origin/{ref}"
    return ref
