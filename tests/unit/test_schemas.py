"""Tests for core Pydantic schemas."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from akr_evals.core.schemas import (
    AKRResponse,
    Category,
    CategoryStats,
    Difficulty,
    EvaluatorResult,
    JudgeScore,
    RunComparison,
    RunSummary,
    TestCase,
    TestDataset,
    TestResult,
)


class TestCategoryEnum:
    """Tests for Category enum."""

    def test_category_values(self) -> None:
        """Verify all category values."""
        assert Category.ONBOARDING.value == "onboarding"
        assert Category.DEBUGGING.value == "debugging"
        assert Category.ARCHITECTURE.value == "architecture"
        assert Category.INCIDENTS.value == "incidents"
        assert Category.POLICY.value == "policy"


class TestDifficultyEnum:
    """Tests for Difficulty enum."""

    def test_difficulty_values(self) -> None:
        """Verify all difficulty values."""
        assert Difficulty.EASY.value == "easy"
        assert Difficulty.MEDIUM.value == "medium"
        assert Difficulty.HARD.value == "hard"


class TestTestCase:
    """Tests for TestCase model."""

    def test_valid_test_case(self) -> None:
        """Test creating a valid TestCase."""
        test_case = TestCase(
            id="onb_001",
            category=Category.ONBOARDING,
            query="How do I set up my development environment?",
            expected_route="doc",
            expected_entities=["setup", "environment"],
            reference_answer="To set up your development environment, follow these steps: " * 5,
            difficulty=Difficulty.EASY,
            metadata={"tags": ["beginner", "setup"]},
        )

        assert test_case.id == "onb_001"
        assert test_case.category == Category.ONBOARDING
        assert test_case.difficulty == Difficulty.EASY
        assert len(test_case.expected_entities) == 2

    def test_invalid_id_format(self) -> None:
        """Test that invalid ID format raises ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            TestCase(
                id="invalid",
                category=Category.ONBOARDING,
                query="How do I set up my dev environment?",
                expected_route="doc",
                reference_answer="To set up your environment, follow these steps: " * 5,
                difficulty=Difficulty.EASY,
            )
        assert "id" in str(exc_info.value)

    def test_valid_id_formats(self) -> None:
        """Test various valid ID formats."""
        valid_ids = ["onb_001", "deb_999", "arc_123"]
        for test_id in valid_ids:
            test_case = TestCase(
                id=test_id,
                category=Category.ONBOARDING,
                query="How do I set up my development environment?",
                expected_route="doc",
                reference_answer="To set up your environment, follow these steps: " * 5,
                difficulty=Difficulty.EASY,
            )
            assert test_case.id == test_id

    def test_query_too_short(self) -> None:
        """Test that query shorter than 10 chars raises ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            TestCase(
                id="onb_001",
                category=Category.ONBOARDING,
                query="Short",
                expected_route="doc",
                reference_answer="To set up your environment, follow these steps: " * 5,
                difficulty=Difficulty.EASY,
            )
        assert "query" in str(exc_info.value)

    def test_query_too_long(self) -> None:
        """Test that query longer than 500 chars raises ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            TestCase(
                id="onb_001",
                category=Category.ONBOARDING,
                query="x" * 501,
                expected_route="doc",
                reference_answer="To set up your environment, follow these steps: " * 5,
                difficulty=Difficulty.EASY,
            )
        assert "query" in str(exc_info.value)

    def test_reference_answer_too_short(self) -> None:
        """Test that reference answer shorter than 50 chars raises ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            TestCase(
                id="onb_001",
                category=Category.ONBOARDING,
                query="How do I set up my development environment?",
                expected_route="doc",
                reference_answer="Short answer",
                difficulty=Difficulty.EASY,
            )
        assert "reference_answer" in str(exc_info.value)

    def test_reference_answer_too_long(self) -> None:
        """Test that reference answer longer than 2000 chars raises ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            TestCase(
                id="onb_001",
                category=Category.ONBOARDING,
                query="How do I set up my development environment?",
                expected_route="doc",
                reference_answer="x" * 2001,
                difficulty=Difficulty.EASY,
            )
        assert "reference_answer" in str(exc_info.value)

    def test_default_values(self) -> None:
        """Test default values for optional fields."""
        test_case = TestCase(
            id="onb_001",
            category=Category.ONBOARDING,
            query="How do I set up my development environment?",
            expected_route="doc",
            reference_answer="To set up your environment, follow these steps: " * 5,
            difficulty=Difficulty.EASY,
        )

        assert test_case.expected_entities == []
        assert test_case.metadata == {}

    def test_immutability(self) -> None:
        """Test that TestCase is immutable (frozen)."""
        test_case = TestCase(
            id="onb_001",
            category=Category.ONBOARDING,
            query="How do I set up my development environment?",
            expected_route="doc",
            reference_answer="To set up your environment, follow these steps: " * 5,
            difficulty=Difficulty.EASY,
        )

        with pytest.raises(ValidationError):
            test_case.id = "onb_002"  # type: ignore


class TestTestDataset:
    """Tests for TestDataset model."""

    def test_valid_dataset(self) -> None:
        """Test creating a valid TestDataset."""
        test_cases = [
            TestCase(
                id="onb_001",
                category=Category.ONBOARDING,
                query="How do I set up my development environment?",
                expected_route="doc",
                reference_answer="To set up your environment, follow these steps: " * 5,
                difficulty=Difficulty.EASY,
            ),
            TestCase(
                id="deb_001",
                category=Category.DEBUGGING,
                query="Why is my build failing with error X?",
                expected_route="search",
                reference_answer="The build error X typically occurs when: " * 5,
                difficulty=Difficulty.MEDIUM,
            ),
        ]

        dataset = TestDataset(
            version="v1",
            created_at=datetime.now(UTC),
            description="Test dataset for evaluation",
            generator_model="gpt-4o",
            test_cases=test_cases,
        )

        assert dataset.version == "v1"
        assert dataset.generator_model == "gpt-4o"
        assert len(dataset.test_cases) == 2

    def test_len_method(self) -> None:
        """Test __len__ method returns test case count."""
        test_cases = [
            TestCase(
                id=f"onb_{i:03d}",
                category=Category.ONBOARDING,
                query=f"Question {i}?",
                expected_route="doc",
                reference_answer="Answer " * 20,
                difficulty=Difficulty.EASY,
            )
            for i in range(1, 6)
        ]

        dataset = TestDataset(
            version="v1",
            created_at=datetime.now(UTC),
            description="Test dataset",
            generator_model="gpt-4o",
            test_cases=test_cases,
        )

        assert len(dataset) == 5

    def test_by_category_computed_property(self) -> None:
        """Test by_category groups test cases correctly."""
        test_cases = [
            TestCase(
                id="onb_001",
                category=Category.ONBOARDING,
                query="Question 1?",
                expected_route="doc",
                reference_answer="Answer " * 20,
                difficulty=Difficulty.EASY,
            ),
            TestCase(
                id="onb_002",
                category=Category.ONBOARDING,
                query="Question 2?",
                expected_route="doc",
                reference_answer="Answer " * 20,
                difficulty=Difficulty.EASY,
            ),
            TestCase(
                id="deb_001",
                category=Category.DEBUGGING,
                query="Question 3?",
                expected_route="search",
                reference_answer="Answer " * 20,
                difficulty=Difficulty.MEDIUM,
            ),
        ]

        dataset = TestDataset(
            version="v1",
            created_at=datetime.now(UTC),
            description="Test dataset",
            generator_model="gpt-4o",
            test_cases=test_cases,
        )

        by_cat = dataset.by_category
        assert len(by_cat[Category.ONBOARDING]) == 2
        assert len(by_cat[Category.DEBUGGING]) == 1
        assert len(by_cat[Category.ARCHITECTURE]) == 0
        assert len(by_cat[Category.INCIDENTS]) == 0
        assert len(by_cat[Category.POLICY]) == 0

    def test_empty_dataset(self) -> None:
        """Test dataset with no test cases."""
        dataset = TestDataset(
            version="v1",
            created_at=datetime.now(UTC),
            description="Empty dataset",
            generator_model="gpt-4o",
            test_cases=[],
        )

        assert len(dataset) == 0
        assert all(len(cases) == 0 for cases in dataset.by_category.values())


class TestAKRResponse:
    """Tests for AKRResponse model."""

    def test_valid_response(self) -> None:
        """Test creating a valid AKRResponse."""
        response = AKRResponse(
            answer="The answer is...",
            route="doc",
            confidence=0.95,
            sources=["doc1", "doc2"],
            latency_ms=342,
        )

        assert response.route == "doc"
        assert response.confidence == 0.95
        assert response.latency_ms == 342

    def test_confidence_boundaries(self) -> None:
        """Test confidence boundary values."""
        # Min value
        response_min = AKRResponse(
            answer="Answer",
            route="doc",
            confidence=0.0,
            latency_ms=100,
        )
        assert response_min.confidence == 0.0

        # Max value
        response_max = AKRResponse(
            answer="Answer",
            route="doc",
            confidence=1.0,
            latency_ms=100,
        )
        assert response_max.confidence == 1.0

    def test_invalid_confidence(self) -> None:
        """Test that invalid confidence raises ValidationError."""
        with pytest.raises(ValidationError):
            AKRResponse(
                answer="Answer",
                route="doc",
                confidence=1.5,
                latency_ms=100,
            )

        with pytest.raises(ValidationError):
            AKRResponse(
                answer="Answer",
                route="doc",
                confidence=-0.1,
                latency_ms=100,
            )

    def test_negative_latency(self) -> None:
        """Test that negative latency raises ValidationError."""
        with pytest.raises(ValidationError):
            AKRResponse(
                answer="Answer",
                route="doc",
                confidence=0.9,
                latency_ms=-1,
            )

    def test_default_sources(self) -> None:
        """Test default empty sources list."""
        response = AKRResponse(
            answer="Answer",
            route="doc",
            confidence=0.9,
            latency_ms=100,
        )
        assert response.sources == []


class TestJudgeScore:
    """Tests for JudgeScore model."""

    def test_valid_score(self) -> None:
        """Test creating a valid JudgeScore."""
        score = JudgeScore(
            accuracy_score=0.8,
            completeness_score=0.9,
            helpfulness_score=0.7,
            accuracy_reasoning="Mostly accurate with one minor error",
            completeness_reasoning="Covers all main points",
            helpfulness_reasoning="Clear and actionable",
            factual_errors=["Minor date discrepancy"],
            missing_aspects=["Could include more examples"],
        )

        assert score.accuracy_score == 0.8
        assert score.completeness_score == 0.9
        assert score.helpfulness_score == 0.7
        assert len(score.factual_errors) == 1
        assert len(score.missing_aspects) == 1

    def test_average_computation(self) -> None:
        """Test average score calculation."""
        score = JudgeScore(
            accuracy_score=0.5,
            completeness_score=0.7,
            helpfulness_score=0.8,
            accuracy_reasoning="Some inaccuracies",
            completeness_reasoning="Good coverage",
            helpfulness_reasoning="Very helpful",
        )

        # (0.5 + 0.7 + 0.8) / 3 = 2.0 / 3 ≈ 0.6667
        assert abs(score.average - 0.6667) < 0.0001

    def test_passed_method_all_pass(self) -> None:
        """Test passed method when all thresholds met."""
        score = JudgeScore(
            accuracy_score=0.8,
            completeness_score=0.8,
            helpfulness_score=0.8,
            accuracy_reasoning="Test",
            completeness_reasoning="Test",
            helpfulness_reasoning="Test",
        )

        assert score.passed(min_accuracy=0.7, min_completeness=0.7, min_helpfulness=0.7)

    def test_passed_method_one_fails(self) -> None:
        """Test passed method when one threshold not met."""
        score = JudgeScore(
            accuracy_score=0.5,
            completeness_score=0.8,
            helpfulness_score=0.8,
            accuracy_reasoning="Test",
            completeness_reasoning="Test",
            helpfulness_reasoning="Test",
        )

        assert not score.passed(min_accuracy=0.7, min_completeness=0.7, min_helpfulness=0.7)

    def test_passed_method_defaults(self) -> None:
        """Test passed method with default thresholds (0.7)."""
        score_pass = JudgeScore(
            accuracy_score=0.7,
            completeness_score=0.7,
            helpfulness_score=0.7,
            accuracy_reasoning="Test",
            completeness_reasoning="Test",
            helpfulness_reasoning="Test",
        )
        assert score_pass.passed()

        score_fail = JudgeScore(
            accuracy_score=0.6,
            completeness_score=0.7,
            helpfulness_score=0.7,
            accuracy_reasoning="Test",
            completeness_reasoning="Test",
            helpfulness_reasoning="Test",
        )
        assert not score_fail.passed()

    def test_score_boundaries(self) -> None:
        """Test score boundary validation."""
        # Valid min
        score_min = JudgeScore(
            accuracy_score=0.0,
            completeness_score=0.0,
            helpfulness_score=0.0,
            accuracy_reasoning="Test",
            completeness_reasoning="Test",
            helpfulness_reasoning="Test",
        )
        assert score_min.average == 0.0

        # Valid max
        score_max = JudgeScore(
            accuracy_score=1.0,
            completeness_score=1.0,
            helpfulness_score=1.0,
            accuracy_reasoning="Test",
            completeness_reasoning="Test",
            helpfulness_reasoning="Test",
        )
        assert score_max.average == 1.0

        # Invalid low
        with pytest.raises(ValidationError):
            JudgeScore(
                accuracy_score=-0.1,
                completeness_score=0.5,
                helpfulness_score=0.5,
                accuracy_reasoning="Test",
                completeness_reasoning="Test",
                helpfulness_reasoning="Test",
            )

        # Invalid high
        with pytest.raises(ValidationError):
            JudgeScore(
                accuracy_score=1.1,
                completeness_score=0.5,
                helpfulness_score=0.5,
                accuracy_reasoning="Test",
                completeness_reasoning="Test",
                helpfulness_reasoning="Test",
            )

    def test_default_empty_lists(self) -> None:
        """Test default empty lists for factual_errors and missing_aspects."""
        score = JudgeScore(
            accuracy_score=0.9,
            completeness_score=0.9,
            helpfulness_score=0.9,
            accuracy_reasoning="Perfect",
            completeness_reasoning="Complete",
            helpfulness_reasoning="Very helpful",
        )

        assert score.factual_errors == []
        assert score.missing_aspects == []


class TestEvaluatorResult:
    """Tests for EvaluatorResult model."""

    def test_valid_result(self) -> None:
        """Test creating a valid EvaluatorResult."""
        result = EvaluatorResult(
            evaluator_name="route",
            passed=True,
            score=1.0,
            details={"expected": "doc", "actual": "doc"},
        )

        assert result.evaluator_name == "route"
        assert result.passed is True
        assert result.score == 1.0

    def test_score_boundaries(self) -> None:
        """Test score validation."""
        # Valid min
        result_min = EvaluatorResult(evaluator_name="test", passed=False, score=0.0)
        assert result_min.score == 0.0

        # Valid max
        result_max = EvaluatorResult(evaluator_name="test", passed=True, score=1.0)
        assert result_max.score == 1.0

        # Invalid
        with pytest.raises(ValidationError):
            EvaluatorResult(evaluator_name="test", passed=True, score=1.5)

    def test_default_details(self) -> None:
        """Test default empty details dict."""
        result = EvaluatorResult(
            evaluator_name="test",
            passed=True,
            score=0.8,
        )
        assert result.details == {}


class TestTestResult:
    """Tests for TestResult model."""

    def test_valid_test_result(self) -> None:
        """Test creating a valid TestResult."""
        akr_response = AKRResponse(
            answer="Answer",
            route="doc",
            confidence=0.9,
            latency_ms=300,
        )

        evaluator_results = [
            EvaluatorResult(evaluator_name="route", passed=True, score=1.0),
            EvaluatorResult(evaluator_name="entity", passed=True, score=0.8),
        ]

        judge_score = JudgeScore(
            accuracy_score=0.8,
            completeness_score=0.8,
            helpfulness_score=0.8,
            accuracy_reasoning="Accurate",
            completeness_reasoning="Complete",
            helpfulness_reasoning="Helpful",
        )

        result = TestResult(
            test_case_id="onb_001",
            run_id="run_123",
            timestamp=datetime.now(UTC),
            akr_response=akr_response,
            evaluator_results=evaluator_results,
            judge_score=judge_score,
            passed=True,
            overall_score=0.9,
            judge_input_tokens=100,
            judge_output_tokens=50,
            judge_cost_usd=0.001,
        )

        assert result.test_case_id == "onb_001"
        assert result.passed is True
        assert len(result.evaluator_results) == 2

    def test_optional_judge_score(self) -> None:
        """Test TestResult without judge score."""
        result = TestResult(
            test_case_id="onb_001",
            run_id="run_123",
            timestamp=datetime.now(UTC),
            akr_response=AKRResponse(
                answer="Answer",
                route="doc",
                confidence=0.9,
                latency_ms=300,
            ),
            evaluator_results=[],
            judge_score=None,
            passed=True,
            overall_score=0.8,
        )

        assert result.judge_score is None
        assert result.judge_input_tokens == 0
        assert result.judge_output_tokens == 0
        assert result.judge_cost_usd == 0.0


class TestCategoryStats:
    """Tests for CategoryStats model."""

    def test_valid_stats(self) -> None:
        """Test creating valid CategoryStats."""
        stats = CategoryStats(
            total=10,
            passed=7,
            failed=3,
            avg_score=0.75,
        )

        assert stats.total == 10
        assert stats.passed == 7
        assert stats.failed == 3


class TestRunSummary:
    """Tests for RunSummary model."""

    def test_valid_summary(self) -> None:
        """Test creating a valid RunSummary."""
        summary = RunSummary(
            run_id="run_123",
            dataset_version="v1",
            config_name="default",
            mock_mode="good",
            started_at=datetime.now(UTC),
            completed_at=datetime.now(UTC),
            total_count=10,
            passed_count=7,
            failed_count=3,
            error_count=0,
            avg_accuracy=3.5,
            avg_completeness=4.0,
            avg_helpfulness=3.8,
            avg_overall_score=0.75,
            by_category={
                "onboarding": CategoryStats(total=5, passed=4, failed=1, avg_score=0.8),
                "debugging": CategoryStats(total=5, passed=3, failed=2, avg_score=0.7),
            },
            total_cost_usd=0.05,
        )

        assert summary.run_id == "run_123"
        assert summary.total_count == 10
        assert summary.passed_count == 7

    def test_pass_rate_computation(self) -> None:
        """Test pass_rate computed property."""
        summary = RunSummary(
            run_id="run_123",
            dataset_version="v1",
            config_name="default",
            mock_mode="good",
            started_at=datetime.now(UTC),
            total_count=10,
            passed_count=7,
            failed_count=3,
            avg_accuracy=3.5,
            avg_completeness=4.0,
            avg_helpfulness=3.8,
            avg_overall_score=0.75,
            by_category={},
        )

        assert summary.pass_rate == 70.0

    def test_pass_rate_zero_total(self) -> None:
        """Test pass_rate with zero total."""
        summary = RunSummary(
            run_id="run_123",
            dataset_version="v1",
            config_name="default",
            mock_mode="good",
            started_at=datetime.now(UTC),
            total_count=0,
            passed_count=0,
            failed_count=0,
            avg_accuracy=0.0,
            avg_completeness=0.0,
            avg_helpfulness=0.0,
            avg_overall_score=0.0,
            by_category={},
        )

        assert summary.pass_rate == 0.0

    def test_incomplete_run(self) -> None:
        """Test RunSummary without completion time."""
        summary = RunSummary(
            run_id="run_123",
            dataset_version="v1",
            config_name="default",
            mock_mode="good",
            started_at=datetime.now(UTC),
            completed_at=None,
            total_count=10,
            passed_count=7,
            failed_count=3,
            avg_accuracy=3.5,
            avg_completeness=4.0,
            avg_helpfulness=3.8,
            avg_overall_score=0.75,
            by_category={},
        )

        assert summary.completed_at is None


class TestRunComparison:
    """Tests for RunComparison model."""

    def test_valid_comparison(self) -> None:
        """Test creating a valid RunComparison."""
        comparison = RunComparison(
            baseline_run_id="run_001",
            comparison_run_id="run_002",
            pass_rate_delta=-15.5,
            avg_score_delta=-0.12,
            is_significant=True,
            p_value=0.03,
            category_deltas={
                "onboarding": -0.05,
                "debugging": -0.20,
            },
            passed_to_failed=["onb_001", "deb_003"],
            failed_to_passed=["arc_002"],
        )

        assert comparison.baseline_run_id == "run_001"
        assert comparison.is_significant is True
        assert len(comparison.passed_to_failed) == 2
        assert len(comparison.failed_to_passed) == 1

    def test_no_flipped_cases(self) -> None:
        """Test comparison with no flipped test cases."""
        comparison = RunComparison(
            baseline_run_id="run_001",
            comparison_run_id="run_002",
            pass_rate_delta=0.0,
            avg_score_delta=0.0,
            is_significant=False,
            category_deltas={},
        )

        assert comparison.passed_to_failed == []
        assert comparison.failed_to_passed == []
        assert comparison.p_value is None


class TestEdgeCases:
    """Additional edge case tests for comprehensive coverage."""

    def test_testcase_boundary_lengths(self) -> None:
        """Test TestCase with exact boundary lengths."""
        # Minimum valid lengths
        test_case_min = TestCase(
            id="onb_001",
            category=Category.ONBOARDING,
            query="x" * 10,  # Exactly 10 chars (minimum)
            expected_route="doc",
            reference_answer="x" * 50,  # Exactly 50 chars (minimum)
            difficulty=Difficulty.EASY,
        )
        assert len(test_case_min.query) == 10
        assert len(test_case_min.reference_answer) == 50

        # Maximum valid lengths
        test_case_max = TestCase(
            id="onb_002",
            category=Category.ONBOARDING,
            query="x" * 500,  # Exactly 500 chars (maximum)
            expected_route="doc",
            reference_answer="x" * 2000,  # Exactly 2000 chars (maximum)
            difficulty=Difficulty.EASY,
        )
        assert len(test_case_max.query) == 500
        assert len(test_case_max.reference_answer) == 2000

    def test_categorystats_negative_validation(self) -> None:
        """Test CategoryStats rejects negative values."""
        with pytest.raises(ValidationError):
            CategoryStats(total=-1, passed=0, failed=0, avg_score=0.0)

        with pytest.raises(ValidationError):
            CategoryStats(total=10, passed=-1, failed=0, avg_score=0.0)

        with pytest.raises(ValidationError):
            CategoryStats(total=10, passed=5, failed=-1, avg_score=0.0)

        with pytest.raises(ValidationError):
            CategoryStats(total=10, passed=5, failed=5, avg_score=-0.1)

    def test_runsummary_negative_counts(self) -> None:
        """Test RunSummary rejects negative counts."""
        with pytest.raises(ValidationError):
            RunSummary(
                run_id="run_123",
                dataset_version="v1",
                config_name="default",
                mock_mode="good",
                started_at=datetime.now(UTC),
                total_count=-1,
                passed_count=0,
                failed_count=0,
                avg_accuracy=0.0,
                avg_completeness=0.0,
                avg_helpfulness=0.0,
                avg_overall_score=0.0,
                by_category={},
            )

    def test_testresult_negative_tokens(self) -> None:
        """Test TestResult rejects negative token counts."""
        with pytest.raises(ValidationError):
            TestResult(
                test_case_id="onb_001",
                run_id="run_123",
                timestamp=datetime.now(UTC),
                akr_response=AKRResponse(
                    answer="Answer",
                    route="doc",
                    confidence=0.9,
                    latency_ms=300,
                ),
                evaluator_results=[],
                passed=True,
                overall_score=0.8,
                judge_input_tokens=-1,  # Invalid negative
            )

    def test_testresult_negative_cost(self) -> None:
        """Test TestResult rejects negative costs."""
        with pytest.raises(ValidationError):
            TestResult(
                test_case_id="onb_001",
                run_id="run_123",
                timestamp=datetime.now(UTC),
                akr_response=AKRResponse(
                    answer="Answer",
                    route="doc",
                    confidence=0.9,
                    latency_ms=300,
                ),
                evaluator_results=[],
                passed=True,
                overall_score=0.8,
                judge_cost_usd=-0.01,  # Invalid negative
            )

    def test_runsummary_negative_cost(self) -> None:
        """Test RunSummary rejects negative costs."""
        with pytest.raises(ValidationError):
            RunSummary(
                run_id="run_123",
                dataset_version="v1",
                config_name="default",
                mock_mode="good",
                started_at=datetime.now(UTC),
                total_count=10,
                passed_count=7,
                failed_count=3,
                avg_accuracy=0.8,
                avg_completeness=0.8,
                avg_helpfulness=0.8,
                avg_overall_score=0.8,
                by_category={},
                total_cost_usd=-0.01,  # Invalid negative
            )

    def test_judgescore_exact_threshold(self) -> None:
        """Test JudgeScore.passed() with exact threshold values."""
        # Exactly at threshold (should pass)
        score = JudgeScore(
            accuracy_score=0.7,
            completeness_score=0.7,
            helpfulness_score=0.7,
            accuracy_reasoning="At threshold",
            completeness_reasoning="At threshold",
            helpfulness_reasoning="At threshold",
        )
        assert score.passed()  # Default thresholds are 0.7

        # Just below threshold (should fail)
        score_below = JudgeScore(
            accuracy_score=0.69,
            completeness_score=0.7,
            helpfulness_score=0.7,
            accuracy_reasoning="Below threshold",
            completeness_reasoning="At threshold",
            helpfulness_reasoning="At threshold",
        )
        assert not score_below.passed()

    def test_testdataset_serialization(self) -> None:
        """Test TestDataset can be serialized and deserialized."""
        test_case = TestCase(
            id="onb_001",
            category=Category.ONBOARDING,
            query="How do I start?",
            expected_route="doc",
            reference_answer="To start, follow these steps: " + "x" * 30,
            difficulty=Difficulty.EASY,
        )

        dataset = TestDataset(
            version="v1",
            created_at=datetime.now(UTC),
            description="Test dataset",
            generator_model="gpt-4o",
            test_cases=[test_case],
        )

        # Serialize to dict
        data = dataset.model_dump()
        assert data["version"] == "v1"
        assert len(data["test_cases"]) == 1
        assert "by_category" in data  # Computed field included

        # Deserialize back
        dataset_restored = TestDataset.model_validate(data)
        assert dataset_restored.version == dataset.version
        assert len(dataset_restored.test_cases) == 1
