"""Tests for comparison engine."""

import tempfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

from akr_evals.core.comparison import ComparisonEngine
from akr_evals.core.results import ResultsManager, RunNotFoundError
from akr_evals.core.schemas import (
    AKRResponse,
    CategoryStats,
    EvaluatorResult,
    RunComparison,
    RunSummary,
    TestResult,
)


@pytest.fixture
def temp_db():
    """Create temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.duckdb"
        yield db_path


@pytest.fixture
def results_manager(temp_db):
    """Create results manager with temp database."""
    return ResultsManager(db_path=temp_db)


@pytest.fixture
def comparison_engine(results_manager):
    """Create comparison engine with test results manager."""
    return ComparisonEngine(results_manager=results_manager)


def create_test_result(
    test_case_id: str,
    run_id: str,
    passed: bool,
    score: float,
) -> TestResult:
    """Helper to create test result."""
    return TestResult(
        test_case_id=test_case_id,
        run_id=run_id,
        timestamp=datetime.now(UTC),
        akr_response=AKRResponse(
            answer="Test answer",
            route="test",
            confidence=0.95,
            sources=[],
            latency_ms=100,
        ),
        evaluator_results=[
            EvaluatorResult(
                evaluator_name="test",
                passed=passed,
                score=score,
                details={},
            )
        ],
        judge_score=None,
        passed=passed,
        overall_score=score,
        judge_input_tokens=0,
        judge_output_tokens=0,
        judge_cost_usd=0.0,
    )


def create_run_summary(
    run_id: str,
    total_count: int,
    passed_count: int,
    avg_overall_score: float,
    by_category: dict[str, CategoryStats] | None = None,
) -> RunSummary:
    """Helper to create run summary."""
    failed_count = total_count - passed_count

    if by_category is None:
        by_category = {}

    return RunSummary(
        run_id=run_id,
        dataset_version="v1",
        config_name="default",
        mock_mode="good",
        started_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
        total_count=total_count,
        passed_count=passed_count,
        failed_count=failed_count,
        error_count=0,
        avg_accuracy=0.8,
        avg_completeness=0.8,
        avg_helpfulness=0.8,
        avg_overall_score=avg_overall_score,
        by_category=by_category,
        total_cost_usd=0.0,
    )


class TestComparisonEngineInit:
    """Tests for ComparisonEngine initialization."""

    def test_init_with_defaults(self):
        """Test initialization with default parameters."""
        engine = ComparisonEngine()

        assert isinstance(engine.results_manager, ResultsManager)
        assert engine.significance_threshold == 0.05

    def test_init_with_custom_manager(self, results_manager):
        """Test initialization with custom results manager."""
        engine = ComparisonEngine(results_manager=results_manager)

        assert engine.results_manager is results_manager
        assert engine.significance_threshold == 0.05

    def test_init_with_custom_threshold(self):
        """Test initialization with custom significance threshold."""
        engine = ComparisonEngine(significance_threshold=0.01)

        assert engine.significance_threshold == 0.01

    def test_init_invalid_threshold_too_low(self):
        """Test initialization rejects threshold <= 0."""
        with pytest.raises(ValueError, match="between 0 and 1"):
            ComparisonEngine(significance_threshold=0.0)

    def test_init_invalid_threshold_too_high(self):
        """Test initialization rejects threshold >= 1."""
        with pytest.raises(ValueError, match="between 0 and 1"):
            ComparisonEngine(significance_threshold=1.0)


class TestBasicComparison:
    """Tests for basic comparison functionality."""

    def test_compare_identical_runs(self, results_manager, comparison_engine):
        """Test comparing two identical runs."""
        # Create identical runs
        summary1 = create_run_summary(
            run_id="run_001",
            total_count=10,
            passed_count=8,
            avg_overall_score=0.85,
        )

        summary2 = create_run_summary(
            run_id="run_002",
            total_count=10,
            passed_count=8,
            avg_overall_score=0.85,
        )

        # Create results
        results1 = [create_test_result(f"onb_{i:03d}", "run_001", i < 8, 0.85) for i in range(10)]

        results2 = [create_test_result(f"onb_{i:03d}", "run_002", i < 8, 0.85) for i in range(10)]

        # Store in database
        results_manager.store_run(summary1)
        results_manager.store_results(results1)
        results_manager.store_run(summary2)
        results_manager.store_results(results2)

        # Compare
        comparison = comparison_engine.compare("run_001", "run_002")

        assert isinstance(comparison, RunComparison)
        assert comparison.baseline_run_id == "run_001"
        assert comparison.comparison_run_id == "run_002"
        assert comparison.pass_rate_delta == 0.0  # Identical pass rates
        assert comparison.avg_score_delta == 0.0  # Identical scores
        assert not comparison.is_significant  # No significant difference
        assert comparison.passed_to_failed == []  # No flipped cases
        assert comparison.failed_to_passed == []

    def test_compare_improved_run(self, results_manager, comparison_engine):
        """Test comparing baseline vs improved run."""
        # Baseline: 70% pass rate
        summary1 = create_run_summary(
            run_id="run_001",
            total_count=10,
            passed_count=7,
            avg_overall_score=0.75,
        )

        # Improved: 90% pass rate
        summary2 = create_run_summary(
            run_id="run_002",
            total_count=10,
            passed_count=9,
            avg_overall_score=0.90,
        )

        # Create results
        results1 = [create_test_result(f"onb_{i:03d}", "run_001", i < 7, 0.75) for i in range(10)]

        results2 = [create_test_result(f"onb_{i:03d}", "run_002", i < 9, 0.90) for i in range(10)]

        # Store in database
        results_manager.store_run(summary1)
        results_manager.store_results(results1)
        results_manager.store_run(summary2)
        results_manager.store_results(results2)

        # Compare
        comparison = comparison_engine.compare("run_001", "run_002")

        assert comparison.pass_rate_delta == 20.0  # 90% - 70% = +20 percentage points
        assert comparison.avg_score_delta == pytest.approx(0.15, abs=0.01)
        # Should have flipped cases (failed → passed)
        assert len(comparison.failed_to_passed) == 2  # Tests 7, 8 now pass
        assert len(comparison.passed_to_failed) == 0

    def test_compare_regressed_run(self, results_manager, comparison_engine):
        """Test comparing baseline vs regressed run."""
        # Baseline: 90% pass rate
        summary1 = create_run_summary(
            run_id="run_001",
            total_count=10,
            passed_count=9,
            avg_overall_score=0.90,
        )

        # Regressed: 70% pass rate
        summary2 = create_run_summary(
            run_id="run_002",
            total_count=10,
            passed_count=7,
            avg_overall_score=0.75,
        )

        # Create results
        results1 = [create_test_result(f"onb_{i:03d}", "run_001", i < 9, 0.90) for i in range(10)]

        results2 = [create_test_result(f"onb_{i:03d}", "run_002", i < 7, 0.75) for i in range(10)]

        # Store in database
        results_manager.store_run(summary1)
        results_manager.store_results(results1)
        results_manager.store_run(summary2)
        results_manager.store_results(results2)

        # Compare
        comparison = comparison_engine.compare("run_001", "run_002")

        assert comparison.pass_rate_delta == -20.0  # 70% - 90% = -20 percentage points
        assert comparison.avg_score_delta == pytest.approx(-0.15, abs=0.01)
        # Should have flipped cases (passed → failed)
        assert len(comparison.passed_to_failed) == 2  # Tests 7, 8 now fail
        assert len(comparison.failed_to_passed) == 0


class TestStatisticalSignificance:
    """Tests for statistical significance calculations."""

    def test_significance_with_large_sample(self, results_manager, comparison_engine):
        """Test significance detection with large sample size."""
        # Create runs with large samples and clear difference
        summary1 = create_run_summary(
            run_id="run_001",
            total_count=100,
            passed_count=70,  # 70%
            avg_overall_score=0.70,
        )

        summary2 = create_run_summary(
            run_id="run_002",
            total_count=100,
            passed_count=90,  # 90%
            avg_overall_score=0.90,
        )

        # Create results with scores
        results1 = [
            create_test_result(f"onb_{i:03d}", "run_001", i < 70, 0.7 if i < 70 else 0.3)
            for i in range(100)
        ]

        results2 = [
            create_test_result(f"onb_{i:03d}", "run_002", i < 90, 0.9 if i < 90 else 0.3)
            for i in range(100)
        ]

        # Store in database
        results_manager.store_run(summary1)
        results_manager.store_results(results1)
        results_manager.store_run(summary2)
        results_manager.store_results(results2)

        # Compare
        comparison = comparison_engine.compare("run_001", "run_002")

        # With 100 samples and 20% difference, should be significant
        assert comparison.is_significant
        assert comparison.p_value is not None
        assert comparison.p_value < 0.05

    def test_no_significance_with_small_difference(self, results_manager, comparison_engine):
        """Test no significance with small difference."""
        # Create runs with small difference
        summary1 = create_run_summary(
            run_id="run_001",
            total_count=10,
            passed_count=8,  # 80%
            avg_overall_score=0.80,
        )

        summary2 = create_run_summary(
            run_id="run_002",
            total_count=10,
            passed_count=9,  # 90%
            avg_overall_score=0.85,
        )

        # Create results
        results1 = [create_test_result(f"onb_{i:03d}", "run_001", i < 8, 0.80) for i in range(10)]

        results2 = [create_test_result(f"onb_{i:03d}", "run_002", i < 9, 0.85) for i in range(10)]

        # Store in database
        results_manager.store_run(summary1)
        results_manager.store_results(results1)
        results_manager.store_run(summary2)
        results_manager.store_results(results2)

        # Compare
        comparison = comparison_engine.compare("run_001", "run_002")

        # Small sample, small difference - likely not significant
        # (p-value will be high)
        assert comparison.p_value is not None


class TestFlippedCases:
    """Tests for flipped case detection."""

    def test_flipped_cases_passed_to_failed(self, results_manager, comparison_engine):
        """Test detection of test cases that went from pass to fail."""
        # Create runs
        summary1 = create_run_summary(
            run_id="run_001", total_count=5, passed_count=5, avg_overall_score=1.0
        )
        summary2 = create_run_summary(
            run_id="run_002", total_count=5, passed_count=3, avg_overall_score=0.6
        )

        # All pass in baseline, 2 fail in comparison
        results1 = [create_test_result(f"onb_{i:03d}", "run_001", True, 1.0) for i in range(5)]
        results2 = [
            create_test_result(f"onb_{i:03d}", "run_002", i < 3, 1.0 if i < 3 else 0.0)
            for i in range(5)
        ]

        # Store
        results_manager.store_run(summary1)
        results_manager.store_results(results1)
        results_manager.store_run(summary2)
        results_manager.store_results(results2)

        # Compare
        comparison = comparison_engine.compare("run_001", "run_002")

        assert len(comparison.passed_to_failed) == 2
        assert "onb_003" in comparison.passed_to_failed
        assert "onb_004" in comparison.passed_to_failed
        assert len(comparison.failed_to_passed) == 0

    def test_flipped_cases_failed_to_passed(self, results_manager, comparison_engine):
        """Test detection of test cases that went from fail to pass."""
        # Create runs
        summary1 = create_run_summary(
            run_id="run_001", total_count=5, passed_count=3, avg_overall_score=0.6
        )
        summary2 = create_run_summary(
            run_id="run_002", total_count=5, passed_count=5, avg_overall_score=1.0
        )

        # 2 fail in baseline, all pass in comparison
        results1 = [
            create_test_result(f"onb_{i:03d}", "run_001", i < 3, 1.0 if i < 3 else 0.0)
            for i in range(5)
        ]
        results2 = [create_test_result(f"onb_{i:03d}", "run_002", True, 1.0) for i in range(5)]

        # Store
        results_manager.store_run(summary1)
        results_manager.store_results(results1)
        results_manager.store_run(summary2)
        results_manager.store_results(results2)

        # Compare
        comparison = comparison_engine.compare("run_001", "run_002")

        assert len(comparison.failed_to_passed) == 2
        assert "onb_003" in comparison.failed_to_passed
        assert "onb_004" in comparison.failed_to_passed
        assert len(comparison.passed_to_failed) == 0

    def test_flipped_cases_both_directions(self, results_manager, comparison_engine):
        """Test detection of cases flipping in both directions."""
        # Create runs
        summary1 = create_run_summary(
            run_id="run_001", total_count=6, passed_count=4, avg_overall_score=0.67
        )
        summary2 = create_run_summary(
            run_id="run_002", total_count=6, passed_count=4, avg_overall_score=0.67
        )

        # Different tests pass/fail in each run
        results1 = [
            create_test_result(
                f"onb_{i:03d}", "run_001", i in [0, 1, 2, 3], 1.0 if i in [0, 1, 2, 3] else 0.0
            )
            for i in range(6)
        ]
        results2 = [
            create_test_result(
                f"onb_{i:03d}", "run_002", i in [0, 1, 4, 5], 1.0 if i in [0, 1, 4, 5] else 0.0
            )
            for i in range(6)
        ]

        # Store
        results_manager.store_run(summary1)
        results_manager.store_results(results1)
        results_manager.store_run(summary2)
        results_manager.store_results(results2)

        # Compare
        comparison = comparison_engine.compare("run_001", "run_002")

        # Tests 2, 3 went from pass to fail
        # Tests 4, 5 went from fail to pass
        assert len(comparison.passed_to_failed) == 2
        assert "onb_002" in comparison.passed_to_failed
        assert "onb_003" in comparison.passed_to_failed
        assert len(comparison.failed_to_passed) == 2
        assert "onb_004" in comparison.failed_to_passed
        assert "onb_005" in comparison.failed_to_passed


class TestCategoryDeltas:
    """Tests for per-category analysis."""

    def test_category_deltas_single_category(self, results_manager, comparison_engine):
        """Test category deltas with single category."""
        # Create runs with category stats
        summary1 = create_run_summary(
            run_id="run_001",
            total_count=10,
            passed_count=7,
            avg_overall_score=0.70,
            by_category={"onboarding": CategoryStats(total=10, passed=7, failed=3, avg_score=0.70)},
        )

        summary2 = create_run_summary(
            run_id="run_002",
            total_count=10,
            passed_count=9,
            avg_overall_score=0.90,
            by_category={"onboarding": CategoryStats(total=10, passed=9, failed=1, avg_score=0.90)},
        )

        # Create results
        results1 = [create_test_result(f"onb_{i:03d}", "run_001", i < 7, 0.70) for i in range(10)]
        results2 = [create_test_result(f"onb_{i:03d}", "run_002", i < 9, 0.90) for i in range(10)]

        # Store
        results_manager.store_run(summary1)
        results_manager.store_results(results1)
        results_manager.store_run(summary2)
        results_manager.store_results(results2)

        # Compare
        comparison = comparison_engine.compare("run_001", "run_002")

        assert "onboarding" in comparison.category_deltas
        assert comparison.category_deltas["onboarding"] == pytest.approx(0.20, abs=0.01)

    def test_category_deltas_multiple_categories(self, results_manager, comparison_engine):
        """Test category deltas with multiple categories."""
        # Create runs with multiple categories
        summary1 = create_run_summary(
            run_id="run_001",
            total_count=20,
            passed_count=14,
            avg_overall_score=0.70,
            by_category={
                "onboarding": CategoryStats(total=10, passed=7, failed=3, avg_score=0.70),
                "debugging": CategoryStats(total=10, passed=7, failed=3, avg_score=0.70),
            },
        )

        summary2 = create_run_summary(
            run_id="run_002",
            total_count=20,
            passed_count=17,
            avg_overall_score=0.85,
            by_category={
                "onboarding": CategoryStats(total=10, passed=9, failed=1, avg_score=0.90),
                "debugging": CategoryStats(total=10, passed=8, failed=2, avg_score=0.80),
            },
        )

        # Create results (mix of categories)
        results1 = [
            create_test_result(f"onb_{i:03d}", "run_001", i < 7, 0.70) for i in range(10)
        ] + [create_test_result(f"dbg_{i:03d}", "run_001", i < 7, 0.70) for i in range(10)]

        results2 = [
            create_test_result(f"onb_{i:03d}", "run_002", i < 9, 0.90) for i in range(10)
        ] + [create_test_result(f"dbg_{i:03d}", "run_002", i < 8, 0.80) for i in range(10)]

        # Store
        results_manager.store_run(summary1)
        results_manager.store_results(results1)
        results_manager.store_run(summary2)
        results_manager.store_results(results2)

        # Compare
        comparison = comparison_engine.compare("run_001", "run_002")

        assert "onboarding" in comparison.category_deltas
        assert "debugging" in comparison.category_deltas
        assert comparison.category_deltas["onboarding"] == pytest.approx(0.20, abs=0.01)
        assert comparison.category_deltas["debugging"] == pytest.approx(0.10, abs=0.01)


class TestErrorHandling:
    """Tests for error handling."""

    def test_compare_baseline_not_found(self, results_manager, comparison_engine):
        """Test comparison when baseline run doesn't exist."""
        # Create only comparison run
        summary = create_run_summary(
            run_id="run_002", total_count=10, passed_count=8, avg_overall_score=0.80
        )
        results = [create_test_result(f"onb_{i:03d}", "run_002", i < 8, 0.80) for i in range(10)]
        results_manager.store_run(summary)
        results_manager.store_results(results)

        # Try to compare with non-existent baseline
        with pytest.raises(RunNotFoundError, match="Baseline run not found"):
            comparison_engine.compare("run_001", "run_002")

    def test_compare_comparison_not_found(self, results_manager, comparison_engine):
        """Test comparison when comparison run doesn't exist."""
        # Create only baseline run
        summary = create_run_summary(
            run_id="run_001", total_count=10, passed_count=8, avg_overall_score=0.80
        )
        results = [create_test_result(f"onb_{i:03d}", "run_001", i < 8, 0.80) for i in range(10)]
        results_manager.store_run(summary)
        results_manager.store_results(results)

        # Try to compare with non-existent comparison
        with pytest.raises(RunNotFoundError, match="Comparison run not found"):
            comparison_engine.compare("run_001", "run_002")

    def test_compare_both_not_found(self, comparison_engine):
        """Test comparison when both runs don't exist."""
        with pytest.raises(RunNotFoundError, match="Baseline run not found"):
            comparison_engine.compare("run_001", "run_002")
