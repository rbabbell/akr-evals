"""Evaluator implementations for AKR response evaluation."""

from abc import ABC, abstractmethod

from akr_evals.core.schemas import AKRResponse, EvaluatorResult, TestCase


class Evaluator(ABC):
    """Abstract base class for all evaluators.

    Evaluators assess AKR responses against test cases using various criteria
    (routing accuracy, entity presence, latency, LLM-based quality, etc.).

    Each evaluator returns an EvaluatorResult with:
    - passed: bool (whether evaluation passed)
    - score: float 0.0-1.0 (numeric score)
    - details: dict (additional context)

    Subclasses must:
    1. Define a unique `name` class attribute
    2. Implement the async `evaluate()` method

    Example:
        class RouteEvaluator(Evaluator):
            name = "route"

            async def evaluate(
                self, test_case: TestCase, response: AKRResponse
            ) -> EvaluatorResult:
                passed = response.route == test_case.expected_route
                return EvaluatorResult(
                    evaluator_name=self.name,
                    passed=passed,
                    score=1.0 if passed else 0.0,
                    details={"expected": test_case.expected_route, "actual": response.route},
                )
    """

    name: str

    @abstractmethod
    async def evaluate(self, test_case: TestCase, response: AKRResponse) -> EvaluatorResult:
        """Evaluate an AKR response against a test case.

        Args:
            test_case: The test case containing expected behavior
            response: The AKR response to evaluate

        Returns:
            EvaluatorResult with passed status, score, and details

        Raises:
            NotImplementedError: If subclass doesn't implement this method
        """
        ...


class RouteEvaluator(Evaluator):
    """Evaluator that checks if the routing decision matches expectations.

    This evaluator performs a simple equality check between the expected route
    and the actual route returned by AKR.

    Scoring:
    - Score 1.0 if routes match exactly (case-sensitive)
    - Score 0.0 if routes don't match

    Example:
        evaluator = RouteEvaluator()
        result = await evaluator.evaluate(test_case, response)
        if result.passed:
            print(f"Correct route: {response.route}")
        else:
            print(f"Expected {test_case.expected_route}, got {response.route}")
    """

    name = "route"

    async def evaluate(self, test_case: TestCase, response: AKRResponse) -> EvaluatorResult:
        """Check if response route matches expected route.

        Args:
            test_case: Test case with expected_route field
            response: AKR response with route field

        Returns:
            EvaluatorResult with passed=True if routes match, score 1.0 or 0.0,
            and details containing expected and actual routes
        """
        passed = response.route == test_case.expected_route

        return EvaluatorResult(
            evaluator_name=self.name,
            passed=passed,
            score=1.0 if passed else 0.0,
            details={
                "expected": test_case.expected_route,
                "actual": response.route,
            },
        )
