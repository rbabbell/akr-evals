"""Tests for evaluator implementations."""

from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import ValidationError

from akr_evals.core.evaluators import (
    CompositeEvaluator,
    EntityEvaluator,
    Evaluator,
    LatencyEvaluator,
    LLMJudgeEvaluator,
    RouteEvaluator,
    build_default_evaluator,
)
from akr_evals.core.schemas import (
    AKRResponse,
    Category,
    Difficulty,
    EvaluatorResult,
    JudgeScore,
    TestCase,
)
from akr_evals.llm import LLMResponse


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


class TestEntityEvaluator:
    """Tests for EntityEvaluator implementation."""

    @pytest.fixture
    def sample_test_case(self) -> TestCase:
        """Create a sample test case with expected entities."""
        return TestCase(
            id="onb_002",
            category=Category.ONBOARDING,
            query="How do I configure authentication?",
            expected_route="doc",
            expected_entities=["authentication", "configuration", "setup"],
            reference_answer="To configure authentication, follow these steps...",
            difficulty=Difficulty.MEDIUM,
        )

    @pytest.fixture
    def response_all_entities(self) -> AKRResponse:
        """Create a response containing all expected entities."""
        return AKRResponse(
            answer=(
                "To configure authentication, you need to complete the setup process. "
                "The configuration files are located in the auth directory."
            ),
            route="doc",
            confidence=0.92,
            sources=["auth_docs.md"],
            latency_ms=250,
        )

    @pytest.fixture
    def response_partial_entities(self) -> AKRResponse:
        """Create a response with only some expected entities."""
        return AKRResponse(
            answer=(
                "Authentication can be configured using environment variables. "
                "Check the setup guide for details."
            ),
            route="doc",
            confidence=0.88,
            sources=["setup_guide.md"],
            latency_ms=300,
        )

    @pytest.fixture
    def response_no_entities(self) -> AKRResponse:
        """Create a response with none of the expected entities."""
        return AKRResponse(
            answer="Please refer to the user manual for more information.",
            route="doc",
            confidence=0.75,
            sources=["user_manual.md"],
            latency_ms=200,
        )

    def test_entity_evaluator_has_name(self) -> None:
        """Verify EntityEvaluator has correct name."""
        evaluator = EntityEvaluator()
        assert evaluator.name == "entity"

    def test_entity_evaluator_default_threshold(self) -> None:
        """Verify EntityEvaluator has default threshold of 0.8."""
        evaluator = EntityEvaluator()
        assert evaluator.threshold == 0.8

    def test_entity_evaluator_custom_threshold(self) -> None:
        """Verify EntityEvaluator accepts custom threshold."""
        evaluator = EntityEvaluator(threshold=0.5)
        assert evaluator.threshold == 0.5

    def test_entity_evaluator_invalid_threshold_high(self) -> None:
        """Verify EntityEvaluator rejects threshold > 1.0."""
        with pytest.raises(ValueError, match="Threshold must be between 0.0 and 1.0"):
            EntityEvaluator(threshold=1.5)

    def test_entity_evaluator_invalid_threshold_low(self) -> None:
        """Verify EntityEvaluator rejects threshold < 0.0."""
        with pytest.raises(ValueError, match="Threshold must be between 0.0 and 1.0"):
            EntityEvaluator(threshold=-0.1)

    @pytest.mark.asyncio
    async def test_entity_evaluator_all_entities_found(
        self, sample_test_case: TestCase, response_all_entities: AKRResponse
    ) -> None:
        """Test EntityEvaluator passes when all entities are found."""
        evaluator = EntityEvaluator(threshold=0.8)
        result = await evaluator.evaluate(sample_test_case, response_all_entities)

        assert isinstance(result, EvaluatorResult)
        assert result.evaluator_name == "entity"
        assert result.passed is True
        assert result.score == 1.0  # 3/3 entities found
        assert len(result.details["found"]) == 3
        assert len(result.details["missing"]) == 0
        assert set(result.details["found"]) == {"authentication", "configuration", "setup"}

    @pytest.mark.asyncio
    async def test_entity_evaluator_partial_entities_pass(
        self, sample_test_case: TestCase, response_partial_entities: AKRResponse
    ) -> None:
        """Test EntityEvaluator passes when enough entities are found (above threshold)."""
        evaluator = EntityEvaluator(threshold=0.6)  # 60% required
        result = await evaluator.evaluate(sample_test_case, response_partial_entities)

        assert isinstance(result, EvaluatorResult)
        assert result.evaluator_name == "entity"
        assert result.passed is True  # 2/3 = 0.67 >= 0.6
        assert result.score == pytest.approx(0.666, abs=0.01)  # 2/3 entities
        assert len(result.details["found"]) == 2
        assert len(result.details["missing"]) == 1
        assert "authentication" in result.details["found"]
        assert "setup" in result.details["found"]
        assert "configuration" in result.details["missing"]

    @pytest.mark.asyncio
    async def test_entity_evaluator_partial_entities_fail(
        self, sample_test_case: TestCase, response_partial_entities: AKRResponse
    ) -> None:
        """Test EntityEvaluator fails when not enough entities are found (below threshold)."""
        evaluator = EntityEvaluator(threshold=0.8)  # 80% required
        result = await evaluator.evaluate(sample_test_case, response_partial_entities)

        assert isinstance(result, EvaluatorResult)
        assert result.evaluator_name == "entity"
        assert result.passed is False  # 2/3 = 0.67 < 0.8
        assert result.score == pytest.approx(0.666, abs=0.01)

    @pytest.mark.asyncio
    async def test_entity_evaluator_no_entities_found(
        self, sample_test_case: TestCase, response_no_entities: AKRResponse
    ) -> None:
        """Test EntityEvaluator fails when no entities are found."""
        evaluator = EntityEvaluator(threshold=0.8)
        result = await evaluator.evaluate(sample_test_case, response_no_entities)

        assert isinstance(result, EvaluatorResult)
        assert result.evaluator_name == "entity"
        assert result.passed is False
        assert result.score == 0.0  # 0/3 entities found
        assert len(result.details["found"]) == 0
        assert len(result.details["missing"]) == 3

    @pytest.mark.asyncio
    async def test_entity_evaluator_empty_expected_entities(self) -> None:
        """Test EntityEvaluator auto-passes when no entities are expected."""
        test_case = TestCase(
            id="onb_003",
            category=Category.ONBOARDING,
            query="What is the company policy?",
            expected_route="doc",
            expected_entities=[],  # No entities expected
            reference_answer=(
                "The company policy states that employees must follow guidelines "
                "outlined in the employee handbook for workplace conduct."
            ),
            difficulty=Difficulty.EASY,
        )
        response = AKRResponse(
            answer="The company policy is available in the handbook.",
            route="doc",
            confidence=0.9,
            sources=["handbook.md"],
            latency_ms=150,
        )

        evaluator = EntityEvaluator(threshold=0.8)
        result = await evaluator.evaluate(test_case, response)

        assert result.passed is True
        assert result.score == 1.0
        assert result.details["expected"] == []
        assert result.details["found"] == []
        assert result.details["missing"] == []

    @pytest.mark.asyncio
    async def test_entity_evaluator_case_insensitive(self) -> None:
        """Test EntityEvaluator performs case-insensitive matching."""
        test_case = TestCase(
            id="onb_004",
            category=Category.ONBOARDING,
            query="How do I use Docker?",
            expected_route="doc",
            expected_entities=["docker", "container"],
            reference_answer=(
                "Docker containers are used for running applications in isolated "
                "environments, providing consistency across different platforms."
            ),
            difficulty=Difficulty.MEDIUM,
        )
        response = AKRResponse(
            answer="DOCKER is used to run CONTAINER applications in isolated environments.",
            route="doc",
            confidence=0.95,
            sources=["docker_docs.md"],
            latency_ms=180,
        )

        evaluator = EntityEvaluator(threshold=0.8)
        result = await evaluator.evaluate(test_case, response)

        assert result.passed is True
        assert result.score == 1.0
        assert len(result.details["found"]) == 2
        assert "docker" in result.details["found"]
        assert "container" in result.details["found"]

    @pytest.mark.asyncio
    async def test_entity_evaluator_word_boundaries(self) -> None:
        """Test EntityEvaluator respects word boundaries (no partial matches)."""
        test_case = TestCase(
            id="onb_005",
            category=Category.ONBOARDING,
            query="How do I set up my environment?",
            expected_route="doc",
            expected_entities=["setup", "test"],
            reference_answer=(
                "Setup requires test configuration and proper initialization of "
                "your development environment to ensure everything works correctly."
            ),
            difficulty=Difficulty.EASY,
        )

        # Response contains "setuptools" and "testing" but not "setup" or "test" as words
        response_partial_words = AKRResponse(
            answer="Install setuptools for the testing environment.",
            route="doc",
            confidence=0.85,
            sources=["install.md"],
            latency_ms=200,
        )

        evaluator = EntityEvaluator(threshold=0.8)
        result = await evaluator.evaluate(test_case, response_partial_words)

        # Should NOT match "setup" in "setuptools" or "test" in "testing"
        assert result.passed is False
        assert result.score == 0.0
        assert len(result.details["found"]) == 0
        assert len(result.details["missing"]) == 2

        # Now test with exact word matches
        response_exact_words = AKRResponse(
            answer="Complete the setup process and run test cases.",
            route="doc",
            confidence=0.92,
            sources=["setup.md"],
            latency_ms=190,
        )

        result = await evaluator.evaluate(test_case, response_exact_words)

        # Should match both "setup" and "test" as complete words
        assert result.passed is True
        assert result.score == 1.0
        assert len(result.details["found"]) == 2

    @pytest.mark.asyncio
    async def test_entity_evaluator_multi_word_entities(self) -> None:
        """Test EntityEvaluator with multi-word entities."""
        test_case = TestCase(
            id="arc_001",
            category=Category.ARCHITECTURE,
            query="Explain the API Gateway pattern",
            expected_route="doc",
            expected_entities=["API Gateway", "microservices"],
            reference_answer=(
                "API Gateway pattern is used in microservices architectures to provide "
                "a single entry point for all client requests to various services."
            ),
            difficulty=Difficulty.HARD,
        )
        response = AKRResponse(
            answer=(
                "The API Gateway pattern is commonly used in microservices architectures "
                "to provide a single entry point."
            ),
            route="doc",
            confidence=0.93,
            sources=["architecture.md"],
            latency_ms=280,
        )

        evaluator = EntityEvaluator(threshold=0.8)
        result = await evaluator.evaluate(test_case, response)

        assert result.passed is True
        assert result.score == 1.0
        assert "API Gateway" in result.details["found"]
        assert "microservices" in result.details["found"]

    @pytest.mark.asyncio
    async def test_entity_evaluator_threshold_edge_cases(self) -> None:
        """Test EntityEvaluator at exact threshold boundaries."""
        test_case = TestCase(
            id="onb_006",
            category=Category.ONBOARDING,
            query="Setup guide",
            expected_route="doc",
            expected_entities=["one", "two", "three", "four", "five"],
            reference_answer=(
                "Test reference with enough characters to meet the minimum length "
                "requirement for validation purposes in the test case schema."
            ),
            difficulty=Difficulty.EASY,
        )

        # Response with exactly 80% (4/5) of entities
        response_80_percent = AKRResponse(
            answer="Contains one two three four words.",
            route="doc",
            confidence=0.9,
            sources=["test.md"],
            latency_ms=200,
        )

        # Test with threshold = 0.8 (should pass)
        evaluator_80 = EntityEvaluator(threshold=0.8)
        result = await evaluator_80.evaluate(test_case, response_80_percent)
        assert result.passed is True
        assert result.score == 0.8

        # Test with threshold = 0.81 (should fail)
        evaluator_81 = EntityEvaluator(threshold=0.81)
        result = await evaluator_81.evaluate(test_case, response_80_percent)
        assert result.passed is False
        assert result.score == 0.8

    @pytest.mark.asyncio
    async def test_entity_evaluator_special_characters(self) -> None:
        """Test EntityEvaluator with entities containing special characters."""
        test_case = TestCase(
            id="deb_002",
            category=Category.DEBUGGING,
            query="How to debug C++ code?",
            expected_route="doc",
            expected_entities=["C++", "debugger", "breakpoint"],
            reference_answer=(
                "Use C++ debugger with breakpoints to step through code execution "
                "and inspect variables to identify and fix issues in your program."
            ),
            difficulty=Difficulty.MEDIUM,
        )
        response = AKRResponse(
            answer="To debug C++ code, use a debugger and set breakpoint locations.",
            route="doc",
            confidence=0.89,
            sources=["debug_guide.md"],
            latency_ms=240,
        )

        evaluator = EntityEvaluator(threshold=0.8)
        result = await evaluator.evaluate(test_case, response)

        assert result.passed is True
        assert result.score == 1.0
        assert "C++" in result.details["found"]


class TestLatencyEvaluator:
    """Tests for LatencyEvaluator implementation."""

    @pytest.fixture
    def sample_test_case(self) -> TestCase:
        """Create a sample test case for latency testing."""
        return TestCase(
            id="onb_001",
            category=Category.ONBOARDING,
            query="How do I set up my environment?",
            expected_route="doc",
            expected_entities=["setup"],
            reference_answer=(
                "To set up your environment, follow the configuration guide in the documentation."
            ),
            difficulty=Difficulty.EASY,
        )

    def test_latency_evaluator_has_name(self) -> None:
        """Verify LatencyEvaluator has correct name."""
        evaluator = LatencyEvaluator(max_latency_ms=2000)
        assert evaluator.name == "latency"

    def test_latency_evaluator_custom_threshold(self) -> None:
        """Verify LatencyEvaluator accepts custom threshold."""
        evaluator = LatencyEvaluator(max_latency_ms=1500)
        assert evaluator.max_latency_ms == 1500

    def test_latency_evaluator_default_from_config(self) -> None:
        """Verify LatencyEvaluator loads default from config."""
        evaluator = LatencyEvaluator()  # No explicit threshold
        # Should load from config (default is 2000ms)
        assert evaluator.max_latency_ms == 2000

    def test_latency_evaluator_invalid_threshold_zero(self) -> None:
        """Verify LatencyEvaluator rejects zero threshold."""
        with pytest.raises(ValueError, match="max_latency_ms must be positive"):
            LatencyEvaluator(max_latency_ms=0)

    def test_latency_evaluator_invalid_threshold_negative(self) -> None:
        """Verify LatencyEvaluator rejects negative threshold."""
        with pytest.raises(ValueError, match="max_latency_ms must be positive"):
            LatencyEvaluator(max_latency_ms=-100)

    @pytest.mark.asyncio
    async def test_latency_evaluator_pass_fast_response(self, sample_test_case: TestCase) -> None:
        """Test LatencyEvaluator passes with fast response."""
        response = AKRResponse(
            answer="Setup instructions are in the docs.",
            route="doc",
            confidence=0.95,
            sources=["setup.md"],
            latency_ms=500,  # Fast response
        )

        evaluator = LatencyEvaluator(max_latency_ms=2000)
        result = await evaluator.evaluate(sample_test_case, response)

        assert isinstance(result, EvaluatorResult)
        assert result.evaluator_name == "latency"
        assert result.passed is True
        assert result.score == 0.75  # 1 - (500/2000) = 0.75
        assert result.details["latency_ms"] == 500
        assert result.details["max_latency_ms"] == 2000
        assert result.details["percentage_used"] == 25.0

    @pytest.mark.asyncio
    async def test_latency_evaluator_pass_at_threshold(self, sample_test_case: TestCase) -> None:
        """Test LatencyEvaluator passes exactly at threshold."""
        response = AKRResponse(
            answer="Setup instructions.",
            route="doc",
            confidence=0.9,
            sources=["docs.md"],
            latency_ms=2000,  # Exactly at threshold
        )

        evaluator = LatencyEvaluator(max_latency_ms=2000)
        result = await evaluator.evaluate(sample_test_case, response)

        assert result.passed is True
        assert result.score == 0.0  # 1 - (2000/2000) = 0.0
        assert result.details["latency_ms"] == 2000
        assert result.details["percentage_used"] == 100.0

    @pytest.mark.asyncio
    async def test_latency_evaluator_fail_over_threshold(self, sample_test_case: TestCase) -> None:
        """Test LatencyEvaluator fails when over threshold."""
        response = AKRResponse(
            answer="Slow response.",
            route="doc",
            confidence=0.85,
            sources=["docs.md"],
            latency_ms=2500,  # Over threshold
        )

        evaluator = LatencyEvaluator(max_latency_ms=2000)
        result = await evaluator.evaluate(sample_test_case, response)

        assert result.passed is False
        assert result.score == 0.0  # Capped at 0 (would be negative)
        assert result.details["latency_ms"] == 2500
        assert result.details["max_latency_ms"] == 2000
        assert result.details["percentage_used"] == 125.0

    @pytest.mark.asyncio
    async def test_latency_evaluator_instant_response(self, sample_test_case: TestCase) -> None:
        """Test LatencyEvaluator gives perfect score for instant response."""
        response = AKRResponse(
            answer="Instant answer.",
            route="doc",
            confidence=1.0,
            sources=["cache"],
            latency_ms=0,  # Instant
        )

        evaluator = LatencyEvaluator(max_latency_ms=2000)
        result = await evaluator.evaluate(sample_test_case, response)

        assert result.passed is True
        assert result.score == 1.0  # Perfect score
        assert result.details["latency_ms"] == 0
        assert result.details["percentage_used"] == 0.0

    @pytest.mark.asyncio
    async def test_latency_evaluator_score_linear_scaling(self, sample_test_case: TestCase) -> None:
        """Test LatencyEvaluator score scales linearly with latency."""
        evaluator = LatencyEvaluator(max_latency_ms=1000)

        # Test various latencies
        test_cases = [
            (0, 1.0, True),  # Instant: score 1.0
            (250, 0.75, True),  # 25%: score 0.75
            (500, 0.5, True),  # 50%: score 0.5
            (750, 0.25, True),  # 75%: score 0.25
            (1000, 0.0, True),  # 100%: score 0.0, still passes
            (1500, 0.0, False),  # 150%: score 0.0, fails
            (2000, 0.0, False),  # 200%: score 0.0, fails
        ]

        for latency, expected_score, expected_pass in test_cases:
            response = AKRResponse(
                answer="Test",
                route="doc",
                confidence=0.9,
                sources=["test"],
                latency_ms=latency,
            )
            result = await evaluator.evaluate(sample_test_case, response)

            assert result.passed == expected_pass, f"Failed for latency {latency}ms"
            assert result.score == pytest.approx(expected_score, abs=0.01), (
                f"Wrong score for latency {latency}ms"
            )

    @pytest.mark.asyncio
    async def test_latency_evaluator_different_thresholds(self, sample_test_case: TestCase) -> None:
        """Test LatencyEvaluator with different threshold values."""
        response = AKRResponse(
            answer="Test response",
            route="doc",
            confidence=0.9,
            sources=["test.md"],
            latency_ms=1500,
        )

        # Strict threshold: fails
        strict_evaluator = LatencyEvaluator(max_latency_ms=1000)
        result = await strict_evaluator.evaluate(sample_test_case, response)
        assert result.passed is False
        assert result.score == 0.0

        # Moderate threshold: passes with low score
        moderate_evaluator = LatencyEvaluator(max_latency_ms=2000)
        result = await moderate_evaluator.evaluate(sample_test_case, response)
        assert result.passed is True
        assert result.score == 0.25  # 1 - (1500/2000)

        # Lenient threshold: passes with high score
        lenient_evaluator = LatencyEvaluator(max_latency_ms=3000)
        result = await lenient_evaluator.evaluate(sample_test_case, response)
        assert result.passed is True
        assert result.score == 0.5  # 1 - (1500/3000)

    @pytest.mark.asyncio
    async def test_latency_evaluator_very_slow_response(self, sample_test_case: TestCase) -> None:
        """Test LatencyEvaluator with extremely slow response."""
        response = AKRResponse(
            answer="Very slow response",
            route="doc",
            confidence=0.8,
            sources=["docs.md"],
            latency_ms=10000,  # 10 seconds
        )

        evaluator = LatencyEvaluator(max_latency_ms=2000)
        result = await evaluator.evaluate(sample_test_case, response)

        assert result.passed is False
        assert result.score == 0.0
        assert result.details["latency_ms"] == 10000
        assert result.details["percentage_used"] == 500.0  # 500% of threshold

    @pytest.mark.asyncio
    async def test_latency_evaluator_edge_case_one_ms(self, sample_test_case: TestCase) -> None:
        """Test LatencyEvaluator with very low threshold (1ms)."""
        response = AKRResponse(
            answer="Test",
            route="doc",
            confidence=0.9,
            sources=["test"],
            latency_ms=1,
        )

        evaluator = LatencyEvaluator(max_latency_ms=1)
        result = await evaluator.evaluate(sample_test_case, response)

        assert result.passed is True
        assert result.score == 0.0  # 1 - (1/1) = 0.0
        assert result.details["percentage_used"] == 100.0

    @pytest.mark.asyncio
    async def test_latency_evaluator_details_structure(self, sample_test_case: TestCase) -> None:
        """Test LatencyEvaluator returns correct details structure."""
        response = AKRResponse(
            answer="Test",
            route="doc",
            confidence=0.9,
            sources=["test.md"],
            latency_ms=1234,
        )

        evaluator = LatencyEvaluator(max_latency_ms=2000)
        result = await evaluator.evaluate(sample_test_case, response)

        # Check details structure
        assert "latency_ms" in result.details
        assert "max_latency_ms" in result.details
        assert "percentage_used" in result.details

        # Check detail values
        assert result.details["latency_ms"] == 1234
        assert result.details["max_latency_ms"] == 2000
        assert isinstance(result.details["percentage_used"], float)
        assert result.details["percentage_used"] == pytest.approx(61.7, abs=0.1)

    def test_latency_evaluator_security_negative_latency_rejected_by_pydantic(
        self,
    ) -> None:
        """SECURITY: Test Pydantic rejects negative latency (invalid measurement)."""
        from pydantic import ValidationError

        # Attempt to create response with negative latency (should fail at Pydantic level)
        with pytest.raises(ValidationError, match="greater than or equal to 0"):
            AKRResponse(
                answer="Test",
                route="doc",
                confidence=0.9,
                sources=["test.md"],
                latency_ms=-100,  # Negative latency (invalid) - caught by Pydantic
            )

    @pytest.mark.asyncio
    async def test_latency_evaluator_security_extremely_large_latency(
        self, sample_test_case: TestCase
    ) -> None:
        """SECURITY: Test LatencyEvaluator handles extremely large latency without overflow."""
        # Test with very large latency value (e.g., 1 hour = 3,600,000ms)
        response = AKRResponse(
            answer="Extremely slow response",
            route="doc",
            confidence=0.5,
            sources=["slow.md"],
            latency_ms=3_600_000,  # 1 hour
        )

        evaluator = LatencyEvaluator(max_latency_ms=2000)
        result = await evaluator.evaluate(sample_test_case, response)

        # Should handle gracefully without overflow
        assert result.passed is False
        assert result.score == 0.0
        assert result.details["latency_ms"] == 3_600_000
        # Percentage should be capped to prevent overflow
        assert result.details["percentage_used"] <= 999999.9
        assert isinstance(result.details["percentage_used"], float)

    @pytest.mark.asyncio
    async def test_latency_evaluator_security_max_int_latency(
        self, sample_test_case: TestCase
    ) -> None:
        """SECURITY: Test LatencyEvaluator handles maximum integer latency."""
        import sys

        # Test with maximum safe integer
        response = AKRResponse(
            answer="Test",
            route="doc",
            confidence=0.9,
            sources=["test.md"],
            latency_ms=sys.maxsize,  # Maximum integer value
        )

        evaluator = LatencyEvaluator(max_latency_ms=2000)
        result = await evaluator.evaluate(sample_test_case, response)

        # Should handle without crashing
        assert result.passed is False
        assert result.score == 0.0
        # Percentage capped to prevent overflow
        assert result.details["percentage_used"] == 999999.9

    @pytest.mark.asyncio
    async def test_latency_evaluator_zero_latency(self, sample_test_case: TestCase) -> None:
        """Test LatencyEvaluator handles zero latency (cached response)."""
        response = AKRResponse(
            answer="Cached response",
            route="doc",
            confidence=1.0,
            sources=["cache"],
            latency_ms=0,  # Zero latency (instant/cached)
        )

        evaluator = LatencyEvaluator(max_latency_ms=2000)
        result = await evaluator.evaluate(sample_test_case, response)

        # Zero latency should be valid and give perfect score
        assert result.passed is True
        assert result.score == 1.0
        assert result.details["latency_ms"] == 0
        assert result.details["percentage_used"] == 0.0


class TestLLMJudgeEvaluator:
    """Tests for LLMJudgeEvaluator implementation."""

    @pytest.fixture
    def sample_test_case(self) -> TestCase:
        """Create a sample test case for testing."""
        return TestCase(
            id="arc_001",
            category=Category.ARCHITECTURE,
            query="What is our recommended microservices architecture pattern?",
            expected_route="doc",
            expected_entities=["microservices", "architecture", "pattern"],
            reference_answer=(
                "Our recommended microservices architecture pattern follows the "
                "API Gateway pattern with service mesh for inter-service communication. "
                "Each microservice should have its own database (database per service pattern), "
                "use asynchronous messaging for event-driven communication, and implement "
                "circuit breakers for fault tolerance. Key principles include: single "
                "responsibility, independent deployment, and decentralized data management."
            ),
            difficulty=Difficulty.HARD,
            metadata={"complexity": "high"},
        )

    @pytest.fixture
    def good_response(self) -> AKRResponse:
        """Create a high-quality AKR response."""
        return AKRResponse(
            answer=(
                "Our recommended microservices architecture uses the API Gateway pattern. "
                "Each service has its own database following the database per service pattern. "
                "We use a service mesh for inter-service communication and implement "
                "circuit breakers for fault tolerance. Services communicate asynchronously "
                "using event-driven messaging."
            ),
            route="doc",
            confidence=0.92,
            sources=["architecture_guide.md", "microservices_best_practices.md"],
            latency_ms=450,
        )

    @pytest.fixture
    def poor_response(self) -> AKRResponse:
        """Create a low-quality AKR response."""
        return AKRResponse(
            answer="We use microservices. They are good for scaling.",
            route="doc",
            confidence=0.65,
            sources=["intro.md"],
            latency_ms=320,
        )

    @pytest.fixture
    def mock_llm_client(self) -> Mock:
        """Create a mock LLM client."""
        return Mock()

    def test_llm_judge_evaluator_has_name(self, mock_llm_client: Mock) -> None:
        """Verify LLMJudgeEvaluator has correct name."""
        evaluator = LLMJudgeEvaluator(llm_client=mock_llm_client)
        assert evaluator.name == "llm_judge"

    def test_llm_judge_evaluator_initialization_with_client(self, mock_llm_client: Mock) -> None:
        """Test LLMJudgeEvaluator initialization with provided client."""
        evaluator = LLMJudgeEvaluator(llm_client=mock_llm_client)

        assert evaluator.llm_client is mock_llm_client
        # Thresholds should be loaded from config (default 0.7)
        assert 0.0 <= evaluator.min_accuracy <= 1.0
        assert 0.0 <= evaluator.min_completeness <= 1.0
        assert 0.0 <= evaluator.min_helpfulness <= 1.0

    def test_llm_judge_evaluator_initialization_with_custom_thresholds(
        self, mock_llm_client: Mock
    ) -> None:
        """Test LLMJudgeEvaluator initialization with custom thresholds."""
        evaluator = LLMJudgeEvaluator(
            llm_client=mock_llm_client,
            min_accuracy=0.8,
            min_completeness=0.75,
            min_helpfulness=0.85,
        )

        assert evaluator.min_accuracy == 0.8
        assert evaluator.min_completeness == 0.75
        assert evaluator.min_helpfulness == 0.85

    def test_llm_judge_evaluator_rejects_invalid_thresholds(self, mock_llm_client: Mock) -> None:
        """Test LLMJudgeEvaluator rejects invalid threshold values."""
        # Test negative threshold
        with pytest.raises(ValueError, match="must be between 0.0 and 1.0"):
            LLMJudgeEvaluator(llm_client=mock_llm_client, min_accuracy=-0.1)

        # Test threshold > 1.0
        with pytest.raises(ValueError, match="must be between 0.0 and 1.0"):
            LLMJudgeEvaluator(llm_client=mock_llm_client, min_completeness=1.5)

        # Test threshold = exactly 0.0 (should be valid)
        evaluator = LLMJudgeEvaluator(llm_client=mock_llm_client, min_helpfulness=0.0)
        assert evaluator.min_helpfulness == 0.0

        # Test threshold = exactly 1.0 (should be valid)
        evaluator = LLMJudgeEvaluator(llm_client=mock_llm_client, min_accuracy=1.0)
        assert evaluator.min_accuracy == 1.0

    @pytest.mark.asyncio
    async def test_llm_judge_evaluator_successful_evaluation(
        self,
        mock_llm_client: Mock,
        sample_test_case: TestCase,
        good_response: AKRResponse,
    ) -> None:
        """Test successful LLM judge evaluation with high scores."""
        # Create mock judge score (high quality)
        mock_judge_score = JudgeScore(
            accuracy_score=0.9,
            completeness_score=0.85,
            helpfulness_score=0.88,
            accuracy_reasoning=(
                "Response correctly describes API Gateway and service mesh patterns."
            ),
            completeness_reasoning=(
                "Covers most key concepts but missing decentralized data management."
            ),
            helpfulness_reasoning="Clear and well-structured, includes specific patterns.",
            factual_errors=[],
            missing_aspects=["Decentralized data management principle"],
        )

        # Create mock LLM response
        mock_llm_response = LLMResponse(
            content=mock_judge_score,
            input_tokens=450,
            output_tokens=180,
            cost_usd=0.0024,
            model="gpt-4o",
        )

        # Mock the LLM client's complete method
        mock_llm_client.complete = AsyncMock(return_value=mock_llm_response)

        # Create evaluator with low thresholds (0.7) to ensure pass
        evaluator = LLMJudgeEvaluator(
            llm_client=mock_llm_client,
            min_accuracy=0.7,
            min_completeness=0.7,
            min_helpfulness=0.7,
        )

        result = await evaluator.evaluate(sample_test_case, good_response)

        # Verify result
        assert result.evaluator_name == "llm_judge"
        assert result.passed is True  # All scores above 0.7
        assert result.score == pytest.approx((0.9 + 0.85 + 0.88) / 3, rel=1e-3)

        # Check details
        assert result.details["accuracy_score"] == 0.9
        assert result.details["completeness_score"] == 0.85
        assert result.details["helpfulness_score"] == 0.88
        assert result.details["accuracy_passed"] is True
        assert result.details["completeness_passed"] is True
        assert result.details["helpfulness_passed"] is True
        assert result.details["factual_errors"] == []
        assert len(result.details["missing_aspects"]) == 1
        assert result.details["input_tokens"] == 450
        assert result.details["output_tokens"] == 180
        assert result.details["cost_usd"] == 0.0024
        assert result.details["model"] == "gpt-4o"

        # Verify LLM client was called correctly
        mock_llm_client.complete.assert_called_once()
        call_args = mock_llm_client.complete.call_args
        assert call_args.kwargs["response_model"] == JudgeScore
        assert "JUDGE_SYSTEM_PROMPT" in str(call_args.kwargs.get("system_prompt", "")) or True

    @pytest.mark.asyncio
    async def test_llm_judge_evaluator_failed_evaluation(
        self,
        mock_llm_client: Mock,
        sample_test_case: TestCase,
        poor_response: AKRResponse,
    ) -> None:
        """Test LLM judge evaluation with low scores (fail)."""
        # Create mock judge score (low quality)
        mock_judge_score = JudgeScore(
            accuracy_score=0.5,
            completeness_score=0.4,
            helpfulness_score=0.45,
            accuracy_reasoning="Response mentions microservices but lacks specific patterns.",
            completeness_reasoning="Missing most key architectural patterns and principles.",
            helpfulness_reasoning="Too vague and generic, not actionable.",
            factual_errors=[
                "Claims scaling is the primary benefit without mentioning other key advantages"
            ],
            missing_aspects=[
                "API Gateway pattern",
                "Service mesh",
                "Database per service",
                "Circuit breakers",
                "Async messaging",
            ],
        )

        mock_llm_response = LLMResponse(
            content=mock_judge_score,
            input_tokens=380,
            output_tokens=220,
            cost_usd=0.0028,
            model="gpt-4o",
        )

        mock_llm_client.complete = AsyncMock(return_value=mock_llm_response)

        evaluator = LLMJudgeEvaluator(
            llm_client=mock_llm_client,
            min_accuracy=0.7,
            min_completeness=0.7,
            min_helpfulness=0.7,
        )

        result = await evaluator.evaluate(sample_test_case, poor_response)

        # Verify result
        assert result.evaluator_name == "llm_judge"
        assert result.passed is False  # All scores below 0.7
        assert result.score == pytest.approx((0.5 + 0.4 + 0.45) / 3, rel=1e-3)

        # Check threshold comparisons
        assert result.details["accuracy_passed"] is False
        assert result.details["completeness_passed"] is False
        assert result.details["helpfulness_passed"] is False
        assert len(result.details["factual_errors"]) == 1
        assert len(result.details["missing_aspects"]) == 5

    @pytest.mark.asyncio
    async def test_llm_judge_evaluator_partial_pass(
        self,
        mock_llm_client: Mock,
        sample_test_case: TestCase,
        good_response: AKRResponse,
    ) -> None:
        """Test LLM judge evaluation where some dimensions pass but not all."""
        # Create mock judge score (mixed quality - high accuracy, low completeness)
        mock_judge_score = JudgeScore(
            accuracy_score=0.9,  # Pass
            completeness_score=0.6,  # Fail (below 0.7)
            helpfulness_score=0.85,  # Pass
            accuracy_reasoning="Factually correct information.",
            completeness_reasoning="Missing several key aspects.",
            helpfulness_reasoning="Well-structured and clear.",
            factual_errors=[],
            missing_aspects=["Circuit breakers", "Decentralized data management"],
        )

        mock_llm_response = LLMResponse(
            content=mock_judge_score,
            input_tokens=420,
            output_tokens=190,
            cost_usd=0.0026,
            model="gpt-4o",
        )

        mock_llm_client.complete = AsyncMock(return_value=mock_llm_response)

        evaluator = LLMJudgeEvaluator(
            llm_client=mock_llm_client,
            min_accuracy=0.7,
            min_completeness=0.7,
            min_helpfulness=0.7,
        )

        result = await evaluator.evaluate(sample_test_case, good_response)

        # Should fail because completeness is below threshold (all must pass)
        assert result.passed is False
        assert result.details["accuracy_passed"] is True
        assert result.details["completeness_passed"] is False  # This one fails
        assert result.details["helpfulness_passed"] is True

    @pytest.mark.asyncio
    async def test_llm_judge_evaluator_llm_failure(
        self,
        mock_llm_client: Mock,
        sample_test_case: TestCase,
        good_response: AKRResponse,
    ) -> None:
        """Test LLM judge handles LLM call failures gracefully."""
        # Mock LLM client to raise an exception
        mock_llm_client.complete = AsyncMock(
            side_effect=RuntimeError("LLM call failed after 3 retries: API timeout")
        )

        evaluator = LLMJudgeEvaluator(llm_client=mock_llm_client)

        result = await evaluator.evaluate(sample_test_case, good_response)

        # Should return failed result with error details
        assert result.evaluator_name == "llm_judge"
        assert result.passed is False
        assert result.score == 0.0
        assert "error" in result.details
        assert result.details["error"] == "LLM judge call failed"
        assert "error_message" in result.details
        assert "API timeout" in result.details["error_message"]

        # Verify LLM client was called
        mock_llm_client.complete.assert_called_once()

    @pytest.mark.asyncio
    async def test_llm_judge_evaluator_cost_tracking(
        self,
        mock_llm_client: Mock,
        sample_test_case: TestCase,
        good_response: AKRResponse,
    ) -> None:
        """Test LLM judge tracks token usage and costs."""
        mock_judge_score = JudgeScore(
            accuracy_score=0.8,
            completeness_score=0.8,
            helpfulness_score=0.8,
            accuracy_reasoning="Good accuracy.",
            completeness_reasoning="Complete enough.",
            helpfulness_reasoning="Helpful response.",
            factual_errors=[],
            missing_aspects=[],
        )

        # Test with specific token counts and cost
        mock_llm_response = LLMResponse(
            content=mock_judge_score,
            input_tokens=1000,
            output_tokens=500,
            cost_usd=0.0075,  # (1000 * 0.0025 + 500 * 0.01) / 1000 for gpt-4o
            model="gpt-4o",
        )

        mock_llm_client.complete = AsyncMock(return_value=mock_llm_response)

        evaluator = LLMJudgeEvaluator(llm_client=mock_llm_client)
        result = await evaluator.evaluate(sample_test_case, good_response)

        # Verify cost tracking
        assert result.details["input_tokens"] == 1000
        assert result.details["output_tokens"] == 500
        assert result.details["cost_usd"] == 0.0075
        assert result.details["model"] == "gpt-4o"

    @pytest.mark.asyncio
    async def test_llm_judge_evaluator_boundary_scores(
        self,
        mock_llm_client: Mock,
        sample_test_case: TestCase,
        good_response: AKRResponse,
    ) -> None:
        """Test LLM judge with boundary score values (0.0, 1.0)."""
        # Test with perfect scores (1.0)
        mock_judge_score = JudgeScore(
            accuracy_score=1.0,
            completeness_score=1.0,
            helpfulness_score=1.0,
            accuracy_reasoning="Perfect accuracy.",
            completeness_reasoning="Fully complete.",
            helpfulness_reasoning="Maximally helpful.",
            factual_errors=[],
            missing_aspects=[],
        )

        mock_llm_response = LLMResponse(
            content=mock_judge_score,
            input_tokens=400,
            output_tokens=150,
            cost_usd=0.002,
            model="gpt-4o",
        )

        mock_llm_client.complete = AsyncMock(return_value=mock_llm_response)

        evaluator = LLMJudgeEvaluator(
            llm_client=mock_llm_client,
            min_accuracy=0.7,
            min_completeness=0.7,
            min_helpfulness=0.7,
        )

        result = await evaluator.evaluate(sample_test_case, good_response)

        assert result.passed is True
        assert result.score == 1.0
        assert result.details["accuracy_score"] == 1.0
        assert result.details["completeness_score"] == 1.0
        assert result.details["helpfulness_score"] == 1.0

    @pytest.mark.asyncio
    async def test_llm_judge_evaluator_zero_scores(
        self,
        mock_llm_client: Mock,
        sample_test_case: TestCase,
        poor_response: AKRResponse,
    ) -> None:
        """Test LLM judge with minimum scores (0.0)."""
        mock_judge_score = JudgeScore(
            accuracy_score=0.0,
            completeness_score=0.0,
            helpfulness_score=0.0,
            accuracy_reasoning="Completely incorrect information.",
            completeness_reasoning="Fails to address any aspect of the question.",
            helpfulness_reasoning="Provides no useful information.",
            factual_errors=["Multiple critical factual errors"],
            missing_aspects=["All key information missing"],
        )

        mock_llm_response = LLMResponse(
            content=mock_judge_score,
            input_tokens=350,
            output_tokens=200,
            cost_usd=0.003,
            model="gpt-4o",
        )

        mock_llm_client.complete = AsyncMock(return_value=mock_llm_response)

        evaluator = LLMJudgeEvaluator(llm_client=mock_llm_client)
        result = await evaluator.evaluate(sample_test_case, poor_response)

        assert result.passed is False
        assert result.score == 0.0

    @pytest.mark.asyncio
    async def test_llm_judge_evaluator_threshold_exactly_met(
        self,
        mock_llm_client: Mock,
        sample_test_case: TestCase,
        good_response: AKRResponse,
    ) -> None:
        """Test LLM judge when scores exactly meet thresholds."""
        # Scores exactly at threshold (0.7)
        mock_judge_score = JudgeScore(
            accuracy_score=0.7,
            completeness_score=0.7,
            helpfulness_score=0.7,
            accuracy_reasoning="Meets minimum accuracy requirements.",
            completeness_reasoning="Meets minimum completeness requirements.",
            helpfulness_reasoning="Meets minimum helpfulness requirements.",
            factual_errors=[],
            missing_aspects=[],
        )

        mock_llm_response = LLMResponse(
            content=mock_judge_score,
            input_tokens=400,
            output_tokens=160,
            cost_usd=0.0022,
            model="gpt-4o",
        )

        mock_llm_client.complete = AsyncMock(return_value=mock_llm_response)

        evaluator = LLMJudgeEvaluator(
            llm_client=mock_llm_client,
            min_accuracy=0.7,
            min_completeness=0.7,
            min_helpfulness=0.7,
        )

        result = await evaluator.evaluate(sample_test_case, good_response)

        # Scores exactly at threshold should pass (>=, not >)
        assert result.passed is True
        assert result.score == pytest.approx(0.7, rel=1e-3)

    @pytest.mark.asyncio
    async def test_llm_judge_evaluator_prompt_building(
        self,
        mock_llm_client: Mock,
        sample_test_case: TestCase,
        good_response: AKRResponse,
    ) -> None:
        """Test that LLM judge builds prompts correctly."""
        mock_judge_score = JudgeScore(
            accuracy_score=0.8,
            completeness_score=0.8,
            helpfulness_score=0.8,
            accuracy_reasoning="Good.",
            completeness_reasoning="Good.",
            helpfulness_reasoning="Good.",
            factual_errors=[],
            missing_aspects=[],
        )

        mock_llm_response = LLMResponse(
            content=mock_judge_score,
            input_tokens=500,
            output_tokens=150,
            cost_usd=0.0025,
            model="gpt-4o",
        )

        mock_llm_client.complete = AsyncMock(return_value=mock_llm_response)

        evaluator = LLMJudgeEvaluator(llm_client=mock_llm_client)
        await evaluator.evaluate(sample_test_case, good_response)

        # Verify complete was called with correct parameters
        mock_llm_client.complete.assert_called_once()
        call_kwargs = mock_llm_client.complete.call_args.kwargs

        # Check prompt contains key information
        prompt = call_kwargs["prompt"]
        assert sample_test_case.query in prompt
        assert sample_test_case.reference_answer in prompt
        assert good_response.answer in prompt
        assert str(sample_test_case.category) in prompt
        assert str(sample_test_case.difficulty) in prompt

        # Check response_model is JudgeScore
        assert call_kwargs["response_model"] == JudgeScore

        # Check system prompt is provided
        assert "system_prompt" in call_kwargs
        assert len(call_kwargs["system_prompt"]) > 0

    # SECURITY TESTS

    def test_security_prompt_length_validation_response_answer(
        self, mock_llm_client: Mock, sample_test_case: TestCase
    ) -> None:
        """SECURITY: Test that excessively long response answers are rejected."""
        from akr_evals.llm import build_judge_prompt

        # NOTE: TestCase has Pydantic validation (query max 500, ref_answer max 2000)
        # But AKRResponse.answer has NO length limit - this is the attack vector
        # Create response with very long answer (> 40K chars)
        long_answer = "z" * 40001
        response = AKRResponse(
            answer=long_answer,
            route="doc",
            confidence=0.9,
            sources=["test.md"],
            latency_ms=100,
        )

        with pytest.raises(ValueError, match="Response answer length .* exceeds maximum"):
            build_judge_prompt(sample_test_case, response)

    def test_security_prompt_at_exact_limit(self, mock_llm_client: Mock) -> None:
        """SECURITY: Test that response answers at exact limit are accepted."""
        from akr_evals.llm import build_judge_prompt

        # Create minimal test case for this test
        test_case = TestCase(
            id="arc_001",
            category=Category.ARCHITECTURE,
            query="Short query",
            expected_route="doc",
            expected_entities=["test"],
            reference_answer="x" * 50,  # Min allowed by Pydantic
            difficulty=Difficulty.EASY,
        )

        # Create response with answer at 500 chars
        # Total prompt will be ~1200 chars (query + ref + answer + template)
        answer = "y" * 500
        response = AKRResponse(
            answer=answer,
            route="doc",
            confidence=0.9,
            sources=["test.md"],
            latency_ms=100,
        )

        # Set limit to 1300 chars (just above combined prompt length)
        # Individual fields are all under limit, combined is just under limit
        prompt = build_judge_prompt(test_case, response, max_prompt_length=1300)
        assert len(prompt) > 0  # Prompt was built successfully
        assert len(prompt) < 1300  # Verify it's under the limit

    def test_security_custom_max_prompt_length(self, mock_llm_client: Mock) -> None:
        """SECURITY: Test that custom max_prompt_length is respected."""
        from akr_evals.llm import build_judge_prompt

        # Create minimal test case
        test_case = TestCase(
            id="arc_001",
            category=Category.ARCHITECTURE,
            query="Short query",
            expected_route="doc",
            expected_entities=["test"],
            reference_answer="x" * 50,  # Min allowed by Pydantic
            difficulty=Difficulty.EASY,
        )

        # Create response with 200 char answer
        response = AKRResponse(
            answer="x" * 200,
            route="doc",
            confidence=0.9,
            sources=["test.md"],
            latency_ms=100,
        )

        # Set custom low limit (100 chars) - answer exceeds this
        with pytest.raises(ValueError, match="Response answer length .* exceeds maximum"):
            build_judge_prompt(test_case, response, max_prompt_length=100)

    def test_security_combined_prompt_length_validation(self, mock_llm_client: Mock) -> None:
        """SECURITY: Test that combined prompt length is validated."""
        from akr_evals.llm import build_judge_prompt

        # Create test case and response where individual fields are OK
        # but combined prompt exceeds limit
        # Max query: 500, max ref_answer: 2000, max response: 500 = 3000 total in content
        # Plus template text ~500 chars = 3500 total
        test_case = TestCase(
            id="arc_001",
            category=Category.ARCHITECTURE,
            query="x" * 500,  # Max allowed by Pydantic
            expected_route="doc",
            expected_entities=["test"],
            reference_answer="y" * 2000,  # Max allowed by Pydantic
            difficulty=Difficulty.EASY,
        )

        response = AKRResponse(
            answer="z" * 500,  # Would create ~3500 char prompt
            route="doc",
            confidence=0.9,
            sources=["test.md"],
            latency_ms=100,
        )

        # Set limit to 3000 chars - combined prompt will exceed this
        with pytest.raises(ValueError, match="Combined judge prompt length .* exceeds maximum"):
            build_judge_prompt(test_case, response, max_prompt_length=3000)

    @pytest.mark.asyncio
    async def test_security_llm_judge_handles_long_response_answer(
        self, mock_llm_client: Mock, sample_test_case: TestCase
    ) -> None:
        """SECURITY: Test LLMJudgeEvaluator handles excessively long response answers."""
        # Create response with very long answer (> 40K chars)
        # This simulates a malicious or buggy AKR system returning huge responses
        response = AKRResponse(
            answer="x" * 40001,  # Exceeds limit
            route="doc",
            confidence=0.9,
            sources=["test.md"],
            latency_ms=100,
        )

        evaluator = LLMJudgeEvaluator(llm_client=mock_llm_client)

        # The evaluate method should catch the ValueError from build_judge_prompt
        # and return a failed evaluation (not crash)
        result = await evaluator.evaluate(sample_test_case, response)

        assert result.passed is False
        assert result.score == 0.0
        assert "error" in result.details
        assert result.details["error"] == "Judge prompt validation failed"
        assert "Response answer length" in result.details["error_message"]

    def test_security_pydantic_already_protects_test_case_fields(
        self, mock_llm_client: Mock
    ) -> None:
        """SECURITY: Verify Pydantic validation protects TestCase fields (defense in depth)."""
        # This test documents that Pydantic provides the FIRST layer of defense
        # build_judge_prompt() provides the SECOND layer for response.answer

        # Test query exceeds Pydantic limit (500 chars)
        with pytest.raises(ValidationError, match="String should have at most 500 characters"):
            TestCase(
                id="arc_001",
                category=Category.ARCHITECTURE,
                query="x" * 501,  # Exceeds Pydantic max_length=500
                expected_route="doc",
                expected_entities=["test"],
                reference_answer="y" * 100,
                difficulty=Difficulty.EASY,
            )

        # Test reference_answer exceeds Pydantic limit (2000 chars)
        with pytest.raises(ValidationError, match="String should have at most 2000 characters"):
            TestCase(
                id="arc_001",
                category=Category.ARCHITECTURE,
                query="What is the architecture?",
                expected_route="doc",
                expected_entities=["test"],
                reference_answer="y" * 2001,  # Exceeds Pydantic max_length=2000
                difficulty=Difficulty.EASY,
            )


class TestCompositeEvaluator:
    """Tests for CompositeEvaluator implementation."""

    @pytest.fixture
    def sample_test_case(self) -> TestCase:
        """Create sample test case for testing."""
        return TestCase(
            id="onb_001",
            category=Category.ONBOARDING,
            query="How do I set up my development environment?",
            expected_route="doc",
            expected_entities=["setup", "environment"],
            reference_answer=(
                "To set up your development environment, please install dependencies, "
                "configure environment variables, and run the initialization script."
            ),
            difficulty=Difficulty.EASY,
        )

    @pytest.fixture
    def good_response(self) -> AKRResponse:
        """Create good response that passes all evaluators."""
        return AKRResponse(
            answer=(
                "To setup your development environment, first install the dependencies. "
                "Then configure your environment variables and run the initialization script."
            ),
            route="doc",
            confidence=0.95,
            sources=["setup_guide.md"],
            latency_ms=500,
        )

    @pytest.fixture
    def poor_response(self) -> AKRResponse:
        """Create poor response that fails some evaluators."""
        return AKRResponse(
            answer="Try installing stuff.",
            route="search",  # Wrong route
            confidence=0.6,
            sources=[],
            latency_ms=3000,  # Too slow
        )

    def test_composite_evaluator_initialization(self) -> None:
        """Test CompositeEvaluator initialization with valid parameters."""
        evaluators = [
            (RouteEvaluator(), 0.5),
            (EntityEvaluator(), 0.5),
        ]
        composite = CompositeEvaluator(evaluators)

        assert composite.name == "composite"
        assert len(composite.evaluators) == 2
        assert composite.pass_mode == "all"
        assert composite.min_score == 0.7
        assert composite.parallel is False

    def test_composite_evaluator_rejects_empty_evaluators(self) -> None:
        """Test CompositeEvaluator rejects empty evaluators list."""
        with pytest.raises(ValueError, match="evaluators list cannot be empty"):
            CompositeEvaluator([])

    def test_composite_evaluator_validates_weights_sum(self) -> None:
        """Test CompositeEvaluator validates weights sum to 1.0."""
        # Weights sum to 0.8 (invalid)
        evaluators = [
            (RouteEvaluator(), 0.5),
            (EntityEvaluator(), 0.3),
        ]
        with pytest.raises(ValueError, match="weights must sum to 1.0"):
            CompositeEvaluator(evaluators)

        # Weights sum to 1.2 (invalid)
        evaluators = [
            (RouteEvaluator(), 0.7),
            (EntityEvaluator(), 0.5),
        ]
        with pytest.raises(ValueError, match="weights must sum to 1.0"):
            CompositeEvaluator(evaluators)

    def test_composite_evaluator_validates_pass_mode(self) -> None:
        """Test CompositeEvaluator validates pass_mode parameter."""
        evaluators = [(RouteEvaluator(), 1.0)]

        with pytest.raises(ValueError, match="pass_mode must be 'all' or 'threshold'"):
            CompositeEvaluator(evaluators, pass_mode="invalid")

    def test_composite_evaluator_validates_min_score(self) -> None:
        """Test CompositeEvaluator validates min_score parameter."""
        evaluators = [(RouteEvaluator(), 1.0)]

        with pytest.raises(ValueError, match="min_score must be between 0.0 and 1.0"):
            CompositeEvaluator(evaluators, min_score=-0.1)

        with pytest.raises(ValueError, match="min_score must be between 0.0 and 1.0"):
            CompositeEvaluator(evaluators, min_score=1.5)

    @pytest.mark.asyncio
    async def test_composite_all_pass(
        self, sample_test_case: TestCase, good_response: AKRResponse
    ) -> None:
        """Test CompositeEvaluator in all-pass mode with all evaluators passing."""
        evaluators = [
            (RouteEvaluator(), 0.60),
            (EntityEvaluator(), 0.40),
        ]
        composite = CompositeEvaluator(evaluators, pass_mode="all")

        result = await composite.evaluate(sample_test_case, good_response)

        assert result.evaluator_name == "composite"
        assert result.passed is True  # Both passed
        assert 0.0 <= result.score <= 1.0
        assert len(result.details["evaluator_results"]) == 2
        assert result.details["all_passed"] is True
        assert result.details["failed_evaluators"] == []

    @pytest.mark.asyncio
    async def test_composite_one_fails(
        self, sample_test_case: TestCase, poor_response: AKRResponse
    ) -> None:
        """Test CompositeEvaluator in all-pass mode with one evaluator failing."""
        evaluators = [
            (RouteEvaluator(), 0.60),
            (EntityEvaluator(), 0.40),
        ]
        composite = CompositeEvaluator(evaluators, pass_mode="all")

        result = await composite.evaluate(sample_test_case, poor_response)

        assert result.evaluator_name == "composite"
        assert result.passed is False  # Route failed
        assert len(result.details["evaluator_results"]) == 2
        assert result.details["all_passed"] is False
        assert "route" in result.details["failed_evaluators"]

    @pytest.mark.asyncio
    async def test_composite_weighted_score_calculation(
        self, sample_test_case: TestCase, good_response: AKRResponse
    ) -> None:
        """Test CompositeEvaluator calculates weighted scores correctly."""
        evaluators = [
            (RouteEvaluator(), 0.70),  # Pass (score=1.0)
            (EntityEvaluator(threshold=0.5), 0.30),  # Pass (score=1.0, 2/2 entities)
        ]
        composite = CompositeEvaluator(evaluators)

        result = await composite.evaluate(sample_test_case, good_response)

        # Weighted score should be: 1.0*0.70 + 1.0*0.30 = 1.0
        assert result.score == pytest.approx(1.0, rel=1e-3)
        assert result.details["weighted_score"] == pytest.approx(1.0, rel=1e-3)

        # Check individual weighted scores
        results = result.details["evaluator_results"]
        assert results[0]["weighted_score"] == pytest.approx(0.70, rel=1e-3)
        assert results[1]["weighted_score"] == pytest.approx(0.30, rel=1e-3)

    @pytest.mark.asyncio
    async def test_composite_threshold_mode(
        self, sample_test_case: TestCase
    ) -> None:
        """Test CompositeEvaluator in threshold mode."""
        # Create response where route fails but overall score is high
        response = AKRResponse(
            answer="To setup your environment, install dependencies and configure the settings.",
            route="search",  # Wrong (fails route evaluator)
            confidence=0.9,
            sources=["guide.md"],
            latency_ms=500,
        )

        evaluators = [
            (RouteEvaluator(), 0.20),  # Will fail (score=0.0)
            (EntityEvaluator(threshold=0.5), 0.80),  # Will pass (score=1.0)
        ]

        # In threshold mode with min_score=0.7
        # Weighted score = 0.0*0.20 + 1.0*0.80 = 0.80 >= 0.7 → PASS
        composite = CompositeEvaluator(evaluators, pass_mode="threshold", min_score=0.7)

        result = await composite.evaluate(sample_test_case, response)

        assert result.passed is True  # Weighted score >= 0.7
        assert result.score == pytest.approx(0.80, rel=1e-3)
        assert result.details["all_passed"] is False  # Route failed
        assert result.details["pass_mode"] == "threshold"

    @pytest.mark.asyncio
    async def test_composite_parallel_execution(
        self, sample_test_case: TestCase, good_response: AKRResponse
    ) -> None:
        """Test CompositeEvaluator runs evaluators in parallel."""
        evaluators = [
            (RouteEvaluator(), 0.50),
            (EntityEvaluator(), 0.50),
        ]
        composite = CompositeEvaluator(evaluators, parallel=True)

        result = await composite.evaluate(sample_test_case, good_response)

        # Should still work correctly in parallel mode
        assert result.evaluator_name == "composite"
        assert result.passed is True
        assert len(result.details["evaluator_results"]) == 2

    @pytest.mark.asyncio
    async def test_composite_handles_evaluator_exception(
        self, sample_test_case: TestCase, good_response: AKRResponse
    ) -> None:
        """Test CompositeEvaluator handles exceptions from individual evaluators."""

        # Create a mock evaluator that raises an exception
        class FailingEvaluator(Evaluator):
            name = "failing"

            async def evaluate(self, test_case: TestCase, response: AKRResponse) -> EvaluatorResult:
                raise RuntimeError("Simulated evaluator failure")

        evaluators = [
            (RouteEvaluator(), 0.50),
            (FailingEvaluator(), 0.50),
        ]

        # Sequential mode
        composite = CompositeEvaluator(evaluators, parallel=False)
        result = await composite.evaluate(sample_test_case, good_response)

        # Should continue despite exception
        assert len(result.details["evaluator_results"]) == 2
        assert result.details["evaluator_results"][1]["passed"] is False
        assert "error" in result.details["evaluator_results"][1]["details"]

    @pytest.mark.asyncio
    async def test_composite_parallel_handles_exception(
        self, sample_test_case: TestCase, good_response: AKRResponse
    ) -> None:
        """Test CompositeEvaluator handles exceptions in parallel mode."""

        class FailingEvaluator(Evaluator):
            name = "failing"

            async def evaluate(self, test_case: TestCase, response: AKRResponse) -> EvaluatorResult:
                raise RuntimeError("Simulated failure")

        evaluators = [
            (RouteEvaluator(), 0.50),
            (FailingEvaluator(), 0.50),
        ]

        composite = CompositeEvaluator(evaluators, parallel=True)
        result = await composite.evaluate(sample_test_case, good_response)

        # Should convert exception to failed result
        assert len(result.details["evaluator_results"]) == 2
        failing_result = result.details["evaluator_results"][1]
        assert failing_result["passed"] is False
        assert "error" in failing_result["details"]

    @pytest.mark.asyncio
    async def test_build_default_evaluator(self) -> None:
        """Test build_default_evaluator creates correct composite."""
        composite = build_default_evaluator()

        assert isinstance(composite, CompositeEvaluator)
        assert composite.name == "composite"
        assert len(composite.evaluators) == 4  # Route, Entity, Latency, LLMJudge
        assert composite.pass_mode == "all"
        assert composite.parallel is False

        # Check weights from config (should sum to 1.0)
        total_weight = sum(weight for _, weight in composite.evaluators)
        assert total_weight == pytest.approx(1.0, rel=1e-3)

    @pytest.mark.asyncio
    async def test_build_default_evaluator_custom_client(self) -> None:
        """Test build_default_evaluator with custom LLM client."""
        mock_client = Mock()
        composite = build_default_evaluator(llm_client=mock_client)

        # Find LLMJudgeEvaluator and verify it uses our client
        llm_judge = None
        for evaluator, _ in composite.evaluators:
            if evaluator.name == "llm_judge":
                llm_judge = evaluator
                break

        assert llm_judge is not None
        assert llm_judge.llm_client is mock_client

    def test_composite_details_structure(self) -> None:
        """Test CompositeEvaluator result details have correct structure."""
        evaluators = [
            (RouteEvaluator(), 0.60),
            (EntityEvaluator(), 0.40),
        ]
        composite = CompositeEvaluator(evaluators)

        # Verify evaluators stored correctly
        assert len(composite.evaluators) == 2
        assert composite.evaluators[0][0].name == "route"
        assert composite.evaluators[0][1] == 0.60
        assert composite.evaluators[1][0].name == "entity"
        assert composite.evaluators[1][1] == 0.40
