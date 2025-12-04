"""Tests for evaluator implementations."""

import pytest

from akr_evals.core.evaluators import Evaluator, RouteEvaluator
from akr_evals.core.schemas import (
    AKRResponse,
    Category,
    Difficulty,
    EvaluatorResult,
    TestCase,
)


class TestEvaluatorBase:
    """Tests for Evaluator abstract base class."""

    def test_evaluator_is_abstract(self) -> None:
        """Verify Evaluator cannot be instantiated directly."""
        with pytest.raises(TypeError, match="Can't instantiate abstract class"):
            Evaluator()  # type: ignore[abstract]

    def test_evaluator_subclass_can_define_name(self) -> None:
        """Verify subclass can define name attribute."""

        class ValidEvaluator(Evaluator):
            name = "valid"

            async def evaluate(self, test_case: TestCase, response: AKRResponse) -> EvaluatorResult:
                return EvaluatorResult(evaluator_name=self.name, passed=True, score=1.0)

        # Should succeed - valid implementation
        evaluator = ValidEvaluator()
        assert evaluator.name == "valid"

    def test_evaluator_requires_evaluate_method(self) -> None:
        """Verify subclass must implement evaluate() method."""

        class IncompleteEvaluator(Evaluator):
            name = "test"
            # Missing evaluate() implementation

        with pytest.raises(TypeError, match="Can't instantiate abstract class"):
            IncompleteEvaluator()  # type: ignore[abstract]


class TestRouteEvaluator:
    """Tests for RouteEvaluator implementation."""

    @pytest.fixture
    def sample_test_case(self) -> TestCase:
        """Create a sample test case for testing."""
        return TestCase(
            id="onb_001",
            category=Category.ONBOARDING,
            query="How do I set up my development environment?",
            expected_route="doc",
            expected_entities=["setup", "environment", "configuration"],
            reference_answer=(
                "To set up your development environment, follow these steps: "
                "1. Install dependencies, 2. Configure environment variables, "
                "3. Run initialization script."
            ),
            difficulty=Difficulty.EASY,
            metadata={"tags": ["setup", "beginner"]},
        )

    @pytest.fixture
    def correct_response(self) -> AKRResponse:
        """Create an AKR response with correct route."""
        return AKRResponse(
            answer=(
                "To set up your development environment, please follow our Getting Started guide..."
            ),
            route="doc",
            confidence=0.95,
            sources=["internal_docs/setup.md"],
            latency_ms=342,
        )

    @pytest.fixture
    def incorrect_response(self) -> AKRResponse:
        """Create an AKR response with incorrect route."""
        return AKRResponse(
            answer="Let me search for setup information...",
            route="search",
            confidence=0.72,
            sources=["search_results"],
            latency_ms=523,
        )

    def test_route_evaluator_has_name(self) -> None:
        """Verify RouteEvaluator has correct name."""
        evaluator = RouteEvaluator()
        assert evaluator.name == "route"

    @pytest.mark.asyncio
    async def test_route_evaluator_pass(
        self, sample_test_case: TestCase, correct_response: AKRResponse
    ) -> None:
        """Test RouteEvaluator passes when routes match."""
        evaluator = RouteEvaluator()
        result = await evaluator.evaluate(sample_test_case, correct_response)

        assert isinstance(result, EvaluatorResult)
        assert result.evaluator_name == "route"
        assert result.passed is True
        assert result.score == 1.0
        assert result.details["expected"] == "doc"
        assert result.details["actual"] == "doc"

    @pytest.mark.asyncio
    async def test_route_evaluator_fail(
        self, sample_test_case: TestCase, incorrect_response: AKRResponse
    ) -> None:
        """Test RouteEvaluator fails when routes don't match."""
        evaluator = RouteEvaluator()
        result = await evaluator.evaluate(sample_test_case, incorrect_response)

        assert isinstance(result, EvaluatorResult)
        assert result.evaluator_name == "route"
        assert result.passed is False
        assert result.score == 0.0
        assert result.details["expected"] == "doc"
        assert result.details["actual"] == "search"

    @pytest.mark.asyncio
    async def test_route_evaluator_case_sensitive(self, sample_test_case: TestCase) -> None:
        """Test RouteEvaluator is case-sensitive."""
        response_uppercase = AKRResponse(
            answer="Answer",
            route="DOC",  # uppercase
            confidence=0.9,
            sources=[],
            latency_ms=100,
        )

        evaluator = RouteEvaluator()
        result = await evaluator.evaluate(sample_test_case, response_uppercase)

        # Should fail because "DOC" != "doc"
        assert result.passed is False
        assert result.score == 0.0
        assert result.details["expected"] == "doc"
        assert result.details["actual"] == "DOC"

    @pytest.mark.asyncio
    async def test_route_evaluator_with_different_routes(self) -> None:
        """Test RouteEvaluator with various route combinations."""
        test_case = TestCase(
            id="deb_001",
            category=Category.DEBUGGING,
            query="Why is my build failing?",
            expected_route="search",
            expected_entities=[],
            reference_answer=(
                "Common build failures are often caused by missing dependencies, "
                "configuration errors, or version mismatches. Check your build logs."
            ),
            difficulty=Difficulty.MEDIUM,
        )

        # Test with matching route
        response_match = AKRResponse(
            answer="Let me search...", route="search", confidence=0.8, sources=[], latency_ms=200
        )
        evaluator = RouteEvaluator()
        result = await evaluator.evaluate(test_case, response_match)
        assert result.passed is True
        assert result.score == 1.0

        # Test with non-matching route
        response_no_match = AKRResponse(
            answer="Check docs...", route="doc", confidence=0.85, sources=[], latency_ms=150
        )
        result = await evaluator.evaluate(test_case, response_no_match)
        assert result.passed is False
        assert result.score == 0.0
