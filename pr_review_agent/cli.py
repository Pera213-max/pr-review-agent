"""Command-line interface for PR Review Agent."""

import argparse
import sys
from pathlib import Path

from . import __version__
from .core import AgentConfig, run_review
from .utils import setup_logging


def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser."""
    parser = argparse.ArgumentParser(
        prog="pr-review-agent",
        description="AI-powered PR review agent with plan/act/reflect loop",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Review changes in demo mode (no API keys needed)
  python -m pr_review_agent run --base origin/main --head HEAD --mode demo

  # Review with OpenAI API (requires OPENAI_API_KEY)
  python -m pr_review_agent run --mode openai

  # Review a diff file
  python -m pr_review_agent run --diff-file changes.diff --mode demo

  # Specify custom output directory
  python -m pr_review_agent run --out-dir ./reports
""",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # Run command
    run_parser = subparsers.add_parser(
        "run",
        help="Run the PR review agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    run_parser.add_argument(
        "--base",
        default="origin/main",
        help="Base ref for comparison (default: origin/main)",
    )

    run_parser.add_argument(
        "--head",
        default="HEAD",
        help="Head ref to review (default: HEAD)",
    )

    run_parser.add_argument(
        "--mode",
        choices=["demo", "openai", "anthropic"],
        default="demo",
        help="LLM mode: demo (no API), openai, or anthropic (default: demo)",
    )

    run_parser.add_argument(
        "--diff-file",
        type=Path,
        help="Path to a diff file instead of running git",
    )

    run_parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("output"),
        help="Output directory for reports (default: output/)",
    )

    run_parser.add_argument(
        "--log-dir",
        type=Path,
        default=Path("logs"),
        help="Directory for log files (default: logs/)",
    )

    run_parser.add_argument(
        "--max-diff-lines",
        type=int,
        default=2000,
        help="Max diff lines before truncation (default: 2000)",
    )

    run_parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging",
    )

    run_parser.add_argument(
        "--no-log-file",
        action="store_true",
        help="Disable writing to log file",
    )

    return parser


def cmd_run(args: argparse.Namespace) -> int:
    """Execute the run command."""
    # Setup logging
    log_dir = None if args.no_log_file else args.log_dir
    logger = setup_logging(log_dir=log_dir, verbose=args.verbose)

    logger.info("=" * 50)
    logger.info("PR Review Agent")
    logger.info("=" * 50)

    # Validate diff file if provided
    if args.diff_file and not args.diff_file.exists():
        logger.error(f"Diff file not found: {args.diff_file}")
        return 1

    # Create config
    config = AgentConfig(
        base=args.base,
        head=args.head,
        mode=args.mode,
        diff_file=args.diff_file,
        output_dir=args.out_dir,
        max_diff_lines=args.max_diff_lines,
    )

    # Run the agent
    try:
        report, md_path, json_path = run_review(config)

        if report is None:
            logger.error("Review failed - no report generated")
            return 1

        print()
        print("Review completed successfully!")
        print(f"  Markdown: {md_path}")
        print(f"  JSON:     {json_path}")
        print()
        print(f"Risk Score: {report.risk_analysis.score}/100")
        print(f"Merge Ready: {'Yes' if report.merge_readiness.ready else 'No'}")

        return 0

    except Exception as e:
        logger.exception(f"Review failed: {e}")
        return 1


def main(argv: list[str] | None = None) -> int:
    """Main entry point."""
    parser = create_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    if args.command == "run":
        return cmd_run(args)

    return 0


if __name__ == "__main__":
    sys.exit(main())
