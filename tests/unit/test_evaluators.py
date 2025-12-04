"""Tests for evaluator implementations."""

import pytest

from akr_evals.core.evaluators import EntityEvaluator, Evaluator, LatencyEvaluator, RouteEvaluator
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
