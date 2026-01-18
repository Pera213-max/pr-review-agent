"""Heuristic rules for risk analysis and code review."""

import re
from dataclasses import dataclass, field

from .schemas import DiffStats, RiskAnalysis
from .utils import get_logger

# Patterns that might indicate secrets in code
SECRET_PATTERNS = [
    (r'(?i)api[_-]?key\s*[=:]\s*["\'][^"\']+["\']', "Potential API key detected"),
    (r'(?i)secret[_-]?key\s*[=:]\s*["\'][^"\']+["\']', "Potential secret key detected"),
    (r'(?i)password\s*[=:]\s*["\'][^"\']+["\']', "Potential hardcoded password"),
    (r'(?i)token\s*[=:]\s*["\'][^"\']+["\']', "Potential token detected"),
    (r"sk-[a-zA-Z0-9]{20,}", "Potential OpenAI API key"),
    (r"sk-ant-[a-zA-Z0-9-]{20,}", "Potential Anthropic API key"),
    (r'(?i)bearer\s+[a-zA-Z0-9_-]{20,}', "Potential Bearer token"),
    (r"ghp_[a-zA-Z0-9]{36}", "Potential GitHub personal access token"),
    (r"-----BEGIN (?:RSA |EC |DSA )?PRIVATE KEY-----", "Private key detected"),
    (r'(?i)aws[_-]?access[_-]?key[_-]?id\s*[=:]\s*["\']?[A-Z0-9]{20}', "Potential AWS access key"),
]

# File patterns that indicate high-risk areas
RISKY_FILE_PATTERNS = [
    (r"(?i)auth", "Authentication-related file"),
    (r"(?i)login", "Login-related file"),
    (r"(?i)password", "Password handling file"),
    (r"(?i)payment", "Payment processing file"),
    (r"(?i)billing", "Billing-related file"),
    (r"(?i)security", "Security-related file"),
    (r"(?i)crypto", "Cryptography-related file"),
    (r"(?i)migration", "Database migration"),
    (r"(?i)\.env", "Environment configuration"),
    (r"(?i)docker", "Docker configuration"),
    (r"(?i)k8s|kubernetes", "Kubernetes configuration"),
    (r"(?i)terraform|\.tf$", "Infrastructure as code"),
    (r"(?i)workflow|\.github", "CI/CD workflow"),
    (r"(?i)permission|rbac|acl", "Permission/access control"),
]

# File extensions for test files
TEST_FILE_PATTERNS = [
    r"test_.*\.py$",
    r".*_test\.py$",
    r".*\.test\.(js|ts|jsx|tsx)$",
    r".*\.spec\.(js|ts|jsx|tsx)$",
    r"tests?/.*\.(py|js|ts)$",
    r"__tests__/.*\.(js|ts|jsx|tsx)$",
]

# Source code file extensions
SOURCE_CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".rs", ".java",
    ".rb", ".php", ".cs", ".cpp", ".c", ".h", ".hpp", ".swift",
    ".kt", ".scala", ".ex", ".exs", ".clj", ".hs",
}


@dataclass
class RuleResult:
    """Result from a single rule check."""

    triggered: bool
    message: str
    severity: int = 1  # 1-10
    file: str = ""
    line: int = 0


@dataclass
class RulesContext:
    """Context for running rule checks."""

    diff: str
    changed_files: list[str]
    stats: DiffStats
    findings: list[RuleResult] = field(default_factory=list)


def check_secrets_in_diff(ctx: RulesContext) -> list[RuleResult]:
    """Check for potential secrets in the diff."""
    results = []
    lines = ctx.diff.split("\n")

    for i, line in enumerate(lines):
        # Only check added lines
        if not line.startswith("+") or line.startswith("+++"):
            continue

        for pattern, message in SECRET_PATTERNS:
            if re.search(pattern, line):
                results.append(RuleResult(
                    triggered=True,
                    message=message,
                    severity=9,
                    line=i,
                ))
                break  # One finding per line

    return results


def check_risky_files(ctx: RulesContext) -> list[RuleResult]:
    """Check if any changed files are in high-risk areas."""
    results = []

    for filepath in ctx.changed_files:
        for pattern, message in RISKY_FILE_PATTERNS:
            if re.search(pattern, filepath):
                results.append(RuleResult(
                    triggered=True,
                    message=f"{message}: {filepath}",
                    severity=6,
                    file=filepath,
                ))
                break

    return results


def check_large_diff(ctx: RulesContext) -> list[RuleResult]:
    """Check if the diff is unusually large."""
    results = []

    if ctx.stats.total_changes > 1000:
        results.append(RuleResult(
            triggered=True,
            message=f"Very large diff ({ctx.stats.total_changes} lines changed) - consider breaking into smaller PRs",
            severity=5,
        ))
    elif ctx.stats.total_changes > 500:
        results.append(RuleResult(
            triggered=True,
            message=f"Large diff ({ctx.stats.total_changes} lines changed)",
            severity=3,
        ))

    if ctx.stats.files_changed > 20:
        results.append(RuleResult(
            triggered=True,
            message=f"Many files changed ({ctx.stats.files_changed}) - harder to review",
            severity=4,
        ))

    return results


def check_missing_tests(ctx: RulesContext) -> list[RuleResult]:
    """Check if source code was changed but no tests were added/modified."""
    results = []

    source_files_changed = []
    test_files_changed = []

    for filepath in ctx.changed_files:
        # Check if it's a test file
        is_test = any(re.search(pattern, filepath) for pattern in TEST_FILE_PATTERNS)

        if is_test:
            test_files_changed.append(filepath)
        else:
            # Check if it's a source code file
            ext = "." + filepath.split(".")[-1] if "." in filepath else ""
            if ext in SOURCE_CODE_EXTENSIONS:
                source_files_changed.append(filepath)

    if source_files_changed and not test_files_changed:
        results.append(RuleResult(
            triggered=True,
            message=f"Source code changed ({len(source_files_changed)} files) but no test files modified",
            severity=4,
        ))

    return results


def check_deleted_code(ctx: RulesContext) -> list[RuleResult]:
    """Check for significant code deletion."""
    results = []

    if ctx.stats.lines_removed > ctx.stats.lines_added * 2 and ctx.stats.lines_removed > 100:
        results.append(RuleResult(
            triggered=True,
            message=f"Significant code deletion ({ctx.stats.lines_removed} lines removed)",
            severity=3,
        ))

    return results


def check_config_changes(ctx: RulesContext) -> list[RuleResult]:
    """Check for changes to configuration files."""
    results = []
    config_patterns = [
        r"\.json$", r"\.ya?ml$", r"\.toml$", r"\.ini$", r"\.cfg$",
        r"package\.json", r"requirements\.txt", r"Cargo\.toml",
        r"pyproject\.toml", r"go\.mod", r"Gemfile",
    ]

    config_files = []
    for filepath in ctx.changed_files:
        if any(re.search(p, filepath) for p in config_patterns):
            config_files.append(filepath)

    if config_files:
        results.append(RuleResult(
            triggered=True,
            message=f"Configuration files changed: {', '.join(config_files[:5])}",
            severity=3,
        ))

    return results


def identify_hotspots(ctx: RulesContext) -> list[str]:
    """Identify files that should be reviewed most carefully."""
    hotspots = []

    # Add risky files
    for filepath in ctx.changed_files:
        for pattern, _ in RISKY_FILE_PATTERNS:
            if re.search(pattern, filepath):
                if filepath not in hotspots:
                    hotspots.append(filepath)
                break

    # If no risky files, take files with most changes (heuristic: larger files in diff)
    if not hotspots and ctx.changed_files:
        # Simple heuristic: take first few changed files
        hotspots = ctx.changed_files[:5]

    return hotspots[:10]  # Max 10 hotspots


def suggest_tests(ctx: RulesContext) -> list[str]:
    """Suggest tests based on the changes."""
    suggestions = []

    for filepath in ctx.changed_files:
        # Skip test files themselves
        if any(re.search(pattern, filepath) for pattern in TEST_FILE_PATTERNS):
            continue

        # Skip non-source files
        ext = "." + filepath.split(".")[-1] if "." in filepath else ""
        if ext not in SOURCE_CODE_EXTENSIONS:
            continue

        # Generate test suggestion
        base_name = filepath.split("/")[-1].rsplit(".", 1)[0]
        suggestions.append(f"Add/update tests for {base_name}")

    # Check for specific patterns in diff
    if re.search(r"(?i)async|await|promise", ctx.diff):
        suggestions.append("Add async/concurrency tests")

    if re.search(r"(?i)api|endpoint|route", ctx.diff):
        suggestions.append("Add API integration tests")

    if re.search(r"(?i)database|query|sql|model", ctx.diff):
        suggestions.append("Add database interaction tests")

    if re.search(r"(?i)auth|login|permission", ctx.diff):
        suggestions.append("Add authentication/authorization tests")

    # Deduplicate and limit
    seen = set()
    unique = []
    for s in suggestions:
        if s not in seen:
            seen.add(s)
            unique.append(s)

    return unique[:10]


def calculate_risk_score(findings: list[RuleResult]) -> int:
    """Calculate overall risk score from findings."""
    if not findings:
        return 0

    # Sum severity scores, weighted
    total = sum(f.severity for f in findings)

    # Normalize to 0-100
    # Assuming max realistic score is around 50 (5 high-severity findings)
    score = min(100, int(total * 2))

    return score


def analyze_diff(diff: str, changed_files: list[str], stats: DiffStats) -> RiskAnalysis:
    """Run all heuristic checks and return risk analysis."""
    logger = get_logger()
    logger.info("Running heuristic risk analysis...")

    ctx = RulesContext(diff=diff, changed_files=changed_files, stats=stats)

    # Run all checks
    all_findings = []
    all_findings.extend(check_secrets_in_diff(ctx))
    all_findings.extend(check_risky_files(ctx))
    all_findings.extend(check_large_diff(ctx))
    all_findings.extend(check_missing_tests(ctx))
    all_findings.extend(check_deleted_code(ctx))
    all_findings.extend(check_config_changes(ctx))

    # Calculate score and extract data
    score = calculate_risk_score(all_findings)
    risks = [f.message for f in all_findings]
    hotspots = identify_hotspots(ctx)
    suggested_tests = suggest_tests(ctx)

    logger.info(f"Risk analysis complete: score={score}, {len(risks)} risks, {len(hotspots)} hotspots")

    return RiskAnalysis(
        score=score,
        risks=risks,
        hotspots=hotspots,
        suggested_tests=suggested_tests,
    )
