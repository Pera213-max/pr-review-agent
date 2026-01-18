"""Tests for Pydantic schemas."""

import json
from datetime import datetime

import pytest
from pydantic import ValidationError

from pr_review_agent.schemas import (
    AgentState,
    DiffStats,
    MergeReadiness,
    ReviewReport,
    RiskAnalysis,
)


class TestDiffStats:
    """Tests for DiffStats schema."""

    def test_valid_stats(self):
        stats = DiffStats(files_changed=5, lines_added=100, lines_removed=50)
        assert stats.files_changed == 5
        assert stats.lines_added == 100
        assert stats.lines_removed == 50

    def test_total_changes(self):
        stats = DiffStats(files_changed=1, lines_added=10, lines_removed=5)
        assert stats.total_changes == 15

    def test_zero_stats(self):
        stats = DiffStats(files_changed=0, lines_added=0, lines_removed=0)
        assert stats.total_changes == 0

    def test_negative_values_rejected(self):
        with pytest.raises(ValidationError):
            DiffStats(files_changed=-1, lines_added=0, lines_removed=0)

    def test_serialization(self):
        stats = DiffStats(files_changed=5, lines_added=100, lines_removed=50)
        data = stats.model_dump()
        assert data == {"files_changed": 5, "lines_added": 100, "lines_removed": 50}


class TestRiskAnalysis:
    """Tests for RiskAnalysis schema."""

    def test_valid_analysis(self):
        analysis = RiskAnalysis(
            score=45,
            risks=["Risk 1", "Risk 2"],
            hotspots=["file1.py", "file2.py"],
            suggested_tests=["Test A"],
        )
        assert analysis.score == 45
        assert len(analysis.risks) == 2
        assert len(analysis.hotspots) == 2

    def test_score_boundaries(self):
        # Valid boundaries
        RiskAnalysis(score=0, risks=[], hotspots=[], suggested_tests=[])
        RiskAnalysis(score=100, risks=[], hotspots=[], suggested_tests=[])

        # Invalid boundaries
        with pytest.raises(ValidationError):
            RiskAnalysis(score=-1, risks=[], hotspots=[], suggested_tests=[])

        with pytest.raises(ValidationError):
            RiskAnalysis(score=101, risks=[], hotspots=[], suggested_tests=[])

    def test_empty_lists_default(self):
        analysis = RiskAnalysis(score=0)
        assert analysis.risks == []
        assert analysis.hotspots == []
        assert analysis.suggested_tests == []


class TestMergeReadiness:
    """Tests for MergeReadiness schema."""

    def test_ready_to_merge(self):
        readiness = MergeReadiness(
            ready=True,
            reason="All checks passed",
            blockers=[],
        )
        assert readiness.ready is True
        assert readiness.reason == "All checks passed"

    def test_not_ready_with_blockers(self):
        readiness = MergeReadiness(
            ready=False,
            reason="Issues found",
            blockers=["Missing tests", "Security concern"],
        )
        assert readiness.ready is False
        assert len(readiness.blockers) == 2

    def test_required_fields(self):
        with pytest.raises(ValidationError):
            MergeReadiness(ready=True)  # Missing reason


class TestReviewReport:
    """Tests for ReviewReport schema."""

    @pytest.fixture
    def valid_report_data(self):
        return {
            "base": "origin/main",
            "head": "HEAD",
            "mode": "demo",
            "stats": DiffStats(files_changed=3, lines_added=50, lines_removed=20),
            "risk_analysis": RiskAnalysis(
                score=25,
                risks=["Minor risk"],
                hotspots=["important.py"],
                suggested_tests=["Add unit test"],
            ),
            "summary": "This PR adds new features.",
            "summary_bullets": ["Added feature X", "Fixed bug Y"],
            "change_overview": "Overview of changes...",
            "notes": "Code looks good.",
            "merge_readiness": MergeReadiness(
                ready=True,
                reason="Ready to merge",
                blockers=[],
            ),
            "changed_files": ["file1.py", "file2.py"],
        }

    def test_valid_report(self, valid_report_data):
        report = ReviewReport(**valid_report_data)
        assert report.base == "origin/main"
        assert report.head == "HEAD"
        assert report.mode == "demo"
        assert report.stats.files_changed == 3
        assert report.risk_analysis.score == 25

    def test_timestamp_auto_generated(self, valid_report_data):
        report = ReviewReport(**valid_report_data)
        assert report.timestamp is not None
        assert isinstance(report.timestamp, datetime)

    def test_custom_timestamp(self, valid_report_data):
        custom_time = datetime(2024, 1, 15, 10, 30, 0)
        valid_report_data["timestamp"] = custom_time
        report = ReviewReport(**valid_report_data)
        assert report.timestamp == custom_time

    def test_json_serialization(self, valid_report_data):
        report = ReviewReport(**valid_report_data)
        json_str = report.model_dump_json_pretty()
        data = json.loads(json_str)

        assert data["base"] == "origin/main"
        assert data["stats"]["files_changed"] == 3
        assert data["risk_analysis"]["score"] == 25

    def test_mode_validation(self, valid_report_data):
        valid_report_data["mode"] = "demo"
        ReviewReport(**valid_report_data)

        valid_report_data["mode"] = "openai"
        ReviewReport(**valid_report_data)

        valid_report_data["mode"] = "anthropic"
        ReviewReport(**valid_report_data)

        valid_report_data["mode"] = "invalid"
        with pytest.raises(ValidationError):
            ReviewReport(**valid_report_data)


class TestAgentState:
    """Tests for AgentState schema."""

    def test_default_state(self):
        state = AgentState()
        assert state.phase == "plan"
        assert state.plan == []
        assert state.iteration == 0
        assert state.max_iterations == 10

    def test_phase_transitions(self):
        state = AgentState(phase="plan")
        assert state.phase == "plan"

        state = AgentState(phase="act")
        assert state.phase == "act"

        state = AgentState(phase="reflect")
        assert state.phase == "reflect"

        state = AgentState(phase="done")
        assert state.phase == "done"

        state = AgentState(phase="error")
        assert state.phase == "error"

    def test_invalid_phase(self):
        with pytest.raises(ValidationError):
            AgentState(phase="invalid")

    def test_state_with_data(self):
        state = AgentState(
            phase="act",
            plan=["step1", "step2"],
            actions_completed=["step0"],
            diff_content="diff content",
            changed_files=["file.py"],
            iteration=2,
        )
        assert len(state.plan) == 2
        assert len(state.actions_completed) == 1
        assert state.iteration == 2
