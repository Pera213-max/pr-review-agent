"""Tests for heuristic rules and risk analysis."""

import pytest

from pr_review_agent.rules import (
    RuleResult,
    RulesContext,
    analyze_diff,
    calculate_risk_score,
    check_large_diff,
    check_missing_tests,
    check_risky_files,
    check_secrets_in_diff,
    identify_hotspots,
    suggest_tests,
)
from pr_review_agent.schemas import DiffStats


@pytest.fixture
def basic_stats():
    """Basic diff stats for testing."""
    return DiffStats(files_changed=3, lines_added=50, lines_removed=20)


@pytest.fixture
def large_stats():
    """Large diff stats for testing."""
    return DiffStats(files_changed=25, lines_added=800, lines_removed=300)


class TestCheckSecretsInDiff:
    """Tests for secret detection."""

    def test_detects_api_key(self, basic_stats):
        diff = '+api_key = "sk-1234567890abcdef"'
        ctx = RulesContext(diff=diff, changed_files=[], stats=basic_stats)
        results = check_secrets_in_diff(ctx)
        assert len(results) >= 1
        assert any("API key" in r.message or "key" in r.message.lower() for r in results)

    def test_detects_openai_key(self, basic_stats):
        diff = '+OPENAI_KEY = "sk-abcdefghijklmnopqrstuvwxyz123456"'
        ctx = RulesContext(diff=diff, changed_files=[], stats=basic_stats)
        results = check_secrets_in_diff(ctx)
        assert len(results) >= 1

    def test_detects_password(self, basic_stats):
        diff = '+password = "supersecret123"'
        ctx = RulesContext(diff=diff, changed_files=[], stats=basic_stats)
        results = check_secrets_in_diff(ctx)
        assert len(results) >= 1
        assert any("password" in r.message.lower() for r in results)

    def test_ignores_removed_lines(self, basic_stats):
        diff = '-api_key = "sk-1234567890abcdef"'  # Removed line
        ctx = RulesContext(diff=diff, changed_files=[], stats=basic_stats)
        results = check_secrets_in_diff(ctx)
        assert len(results) == 0

    def test_no_secrets_clean_diff(self, basic_stats):
        diff = '+def hello():\n+    print("Hello, World!")'
        ctx = RulesContext(diff=diff, changed_files=[], stats=basic_stats)
        results = check_secrets_in_diff(ctx)
        assert len(results) == 0


class TestCheckRiskyFiles:
    """Tests for risky file detection."""

    def test_detects_auth_file(self, basic_stats):
        files = ["src/auth/login.py", "tests/test_utils.py"]
        ctx = RulesContext(diff="", changed_files=files, stats=basic_stats)
        results = check_risky_files(ctx)
        assert len(results) >= 1
        assert any("auth" in r.message.lower() for r in results)

    def test_detects_payment_file(self, basic_stats):
        files = ["services/payment_processor.py"]
        ctx = RulesContext(diff="", changed_files=files, stats=basic_stats)
        results = check_risky_files(ctx)
        assert len(results) >= 1
        assert any("payment" in r.message.lower() for r in results)

    def test_detects_docker_file(self, basic_stats):
        files = ["Dockerfile", "docker-compose.yml"]
        ctx = RulesContext(diff="", changed_files=files, stats=basic_stats)
        results = check_risky_files(ctx)
        assert len(results) >= 1

    def test_no_risky_files(self, basic_stats):
        files = ["src/utils.py", "README.md"]
        ctx = RulesContext(diff="", changed_files=files, stats=basic_stats)
        results = check_risky_files(ctx)
        assert len(results) == 0


class TestCheckLargeDiff:
    """Tests for large diff detection."""

    def test_detects_very_large_diff(self, large_stats):
        ctx = RulesContext(diff="", changed_files=[], stats=large_stats)
        results = check_large_diff(ctx)
        assert len(results) >= 1
        assert any("large" in r.message.lower() or "many files" in r.message.lower() for r in results)

    def test_small_diff_ok(self, basic_stats):
        ctx = RulesContext(diff="", changed_files=[], stats=basic_stats)
        results = check_large_diff(ctx)
        # Small diff should have no large diff warnings
        assert not any("very large" in r.message.lower() for r in results)


class TestCheckMissingTests:
    """Tests for missing test detection."""

    def test_detects_missing_tests(self, basic_stats):
        files = ["src/core.py", "src/utils.py"]  # Source but no tests
        ctx = RulesContext(diff="", changed_files=files, stats=basic_stats)
        results = check_missing_tests(ctx)
        assert len(results) == 1
        assert "test" in results[0].message.lower()

    def test_tests_present(self, basic_stats):
        files = ["src/core.py", "tests/test_core.py"]
        ctx = RulesContext(diff="", changed_files=files, stats=basic_stats)
        results = check_missing_tests(ctx)
        assert len(results) == 0

    def test_only_tests_changed(self, basic_stats):
        files = ["tests/test_core.py", "tests/test_utils.py"]
        ctx = RulesContext(diff="", changed_files=files, stats=basic_stats)
        results = check_missing_tests(ctx)
        assert len(results) == 0


class TestIdentifyHotspots:
    """Tests for hotspot identification."""

    def test_identifies_auth_as_hotspot(self, basic_stats):
        files = ["src/auth.py", "src/utils.py", "README.md"]
        ctx = RulesContext(diff="", changed_files=files, stats=basic_stats)
        hotspots = identify_hotspots(ctx)
        assert "src/auth.py" in hotspots

    def test_limits_hotspots(self, basic_stats):
        files = [f"file{i}.py" for i in range(20)]
        ctx = RulesContext(diff="", changed_files=files, stats=basic_stats)
        hotspots = identify_hotspots(ctx)
        assert len(hotspots) <= 10


class TestSuggestTests:
    """Tests for test suggestion generation."""

    def test_suggests_tests_for_source_files(self, basic_stats):
        files = ["src/core.py", "src/utils.py"]
        ctx = RulesContext(diff="", changed_files=files, stats=basic_stats)
        suggestions = suggest_tests(ctx)
        assert len(suggestions) >= 1

    def test_suggests_api_tests(self, basic_stats):
        diff = "+def api_endpoint():\n+    pass"
        ctx = RulesContext(diff=diff, changed_files=["api.py"], stats=basic_stats)
        suggestions = suggest_tests(ctx)
        assert any("api" in s.lower() for s in suggestions)


class TestCalculateRiskScore:
    """Tests for risk score calculation."""

    def test_no_findings_zero_score(self):
        score = calculate_risk_score([])
        assert score == 0

    def test_high_severity_increases_score(self):
        findings = [RuleResult(triggered=True, message="test", severity=9)]
        score = calculate_risk_score(findings)
        assert score > 0

    def test_multiple_findings_accumulate(self):
        findings = [
            RuleResult(triggered=True, message="test1", severity=5),
            RuleResult(triggered=True, message="test2", severity=5),
        ]
        score = calculate_risk_score(findings)
        single_finding = [RuleResult(triggered=True, message="test", severity=5)]
        single_score = calculate_risk_score(single_finding)
        assert score > single_score

    def test_score_capped_at_100(self):
        findings = [RuleResult(triggered=True, message=f"test{i}", severity=10) for i in range(20)]
        score = calculate_risk_score(findings)
        assert score <= 100


class TestAnalyzeDiff:
    """Integration tests for full diff analysis."""

    def test_full_analysis(self, basic_stats):
        diff = """+def new_feature():
+    api_key = "test"  # Not a real secret pattern
+    return "hello"
"""
        files = ["src/feature.py"]
        result = analyze_diff(diff, files, basic_stats)

        assert result.score >= 0
        assert result.score <= 100
        assert isinstance(result.risks, list)
        assert isinstance(result.hotspots, list)
        assert isinstance(result.suggested_tests, list)

    def test_empty_diff(self):
        stats = DiffStats(files_changed=0, lines_added=0, lines_removed=0)
        result = analyze_diff("", [], stats)
        assert result.score == 0
