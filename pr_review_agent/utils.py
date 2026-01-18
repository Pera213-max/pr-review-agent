"""Utility functions for logging and helpers."""

import logging
import sys
from datetime import datetime
from pathlib import Path


def setup_logging(log_dir: Path | None = None, verbose: bool = False) -> logging.Logger:
    """Configure logging with file and console handlers."""
    logger = logging.getLogger("pr_review_agent")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)

    # Clear existing handlers
    logger.handlers.clear()

    # Console handler
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.DEBUG if verbose else logging.INFO)
    console_fmt = logging.Formatter("%(levelname)s: %(message)s")
    console.setFormatter(console_fmt)
    logger.addHandler(console)

    # File handler (if log_dir provided)
    if log_dir:
        log_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = log_dir / f"run_{timestamp}.log"
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_fmt = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
        file_handler.setFormatter(file_fmt)
        logger.addHandler(file_handler)
        logger.info(f"Log file: {log_file}")

    return logger


def get_logger() -> logging.Logger:
    """Get the package logger."""
    return logging.getLogger("pr_review_agent")


def truncate_text(text: str, max_lines: int = 2000) -> tuple[str, bool]:
    """Truncate text to max lines, return (text, was_truncated)."""
    lines = text.splitlines()
    if len(lines) <= max_lines:
        return text, False
    truncated = "\n".join(lines[:max_lines])
    truncated += f"\n\n... (truncated, {len(lines) - max_lines} more lines)"
    return truncated, True


def generate_timestamp() -> str:
    """Generate a timestamp string for filenames."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def ensure_dir(path: Path) -> Path:
    """Ensure directory exists and return it."""
    path.mkdir(parents=True, exist_ok=True)
    return path
