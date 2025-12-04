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


class EntityEvaluator(Evaluator):
    """Evaluator that checks if expected entities appear in the response.

    This evaluator performs case-insensitive word-boundary matching to find
    entities in the response answer. It calculates a score based on the
    proportion of expected entities found.

    Scoring:
    - Score = found_count / expected_count
    - Pass if score >= threshold
    - Auto-pass if expected_entities is empty

    Args:
        threshold: Minimum proportion of entities that must be found (0.0-1.0)

    Example:
        evaluator = EntityEvaluator(threshold=0.8)
        result = await evaluator.evaluate(test_case, response)
        if result.passed:
            found = len(result.details['found'])
            expected = len(result.details['expected'])
            print(f"Found {found} of {expected} entities")
    """

    name = "entity"

    def __init__(self, threshold: float = 0.8) -> None:
        """Initialize EntityEvaluator.

        Args:
            threshold: Minimum proportion of entities required (default: 0.8 = 80%)

        Raises:
            ValueError: If threshold is not between 0.0 and 1.0
        """
        if not 0.0 <= threshold <= 1.0:
            raise ValueError(f"Threshold must be between 0.0 and 1.0, got {threshold}")
        self.threshold = threshold

    async def evaluate(self, test_case: TestCase, response: AKRResponse) -> EvaluatorResult:
        """Check if expected entities appear in response answer.

        Args:
            test_case: Test case with expected_entities field
            response: AKR response with answer field

        Returns:
            EvaluatorResult with:
            - passed=True if score >= threshold
            - score = found_count / expected_count (or 1.0 if no entities expected)
            - details with expected, found, missing entities, and threshold
        """
        # Auto-pass if no entities expected
        if not test_case.expected_entities:
            return EvaluatorResult(
                evaluator_name=self.name,
                passed=True,
                score=1.0,
                details={
                    "expected": [],
                    "found": [],
                    "missing": [],
                    "threshold": self.threshold,
                },
            )

        # Case-insensitive search with word boundaries
        answer_lower = response.answer.lower()
        found: list[str] = []
        missing: list[str] = []

        for entity in test_case.expected_entities:
            entity_lower = entity.lower()
            # Check if entity appears as a word (not partial match)
            # Use word boundary checking to avoid false positives
            if self._is_word_in_text(entity_lower, answer_lower):
                found.append(entity)
            else:
                missing.append(entity)

        # Calculate score
        score = len(found) / len(test_case.expected_entities)
        passed = score >= self.threshold

        return EvaluatorResult(
            evaluator_name=self.name,
            passed=passed,
            score=score,
            details={
                "expected": test_case.expected_entities,
                "found": found,
                "missing": missing,
                "threshold": self.threshold,
            },
        )

    def _is_word_in_text(self, word: str, text: str) -> bool:
        """Check if word appears in text with word boundaries.

        This prevents partial matches like "setup" matching "setuptools".
        Handles special characters like "C++" correctly.

        Args:
            word: Word to search for (already lowercased)
            text: Text to search in (already lowercased)

        Returns:
            True if word appears as a complete word in text
        """
        import re

        # Escape special regex characters in the word
        escaped_word = re.escape(word)

        # Check if the word starts/ends with alphanumeric characters
        # If so, use word boundaries; otherwise, use lookahead/lookbehind for spaces/punctuation
        starts_alnum = word[0].isalnum() if word else False
        ends_alnum = word[-1].isalnum() if word else False

        # Build pattern with appropriate boundaries
        if starts_alnum and ends_alnum:
            # Standard word: use \b boundaries on both sides
            pattern = rf"\b{escaped_word}\b"
        elif starts_alnum and not ends_alnum:
            # Word starts with alnum but ends with special char (unlikely but handle it)
            pattern = rf"\b{escaped_word}(?!\w)"
        elif not starts_alnum and ends_alnum:
            # Word starts with special char but ends with alnum (unlikely but handle it)
            pattern = rf"(?<!\w){escaped_word}\b"
        else:
            # Both ends are special characters (like "C++")
            # Use lookahead/lookbehind for non-alphanumeric or start/end of string
            pattern = rf"(?<![a-z0-9]){escaped_word}(?![a-z0-9])"

        return bool(re.search(pattern, text))


class LatencyEvaluator(Evaluator):
    """Evaluator that checks if response latency is within acceptable bounds.

    This evaluator measures whether the AKR response time meets performance requirements.
    It provides a graduated scoring system where responses well under the threshold score
    higher than those near the threshold.

    Scoring:
    - Pass if latency_ms <= max_latency_ms
    - Score = max(0, 1 - (latency_ms / max_latency_ms)) capped at 1.0
    - Faster responses (lower latency) get higher scores

    Args:
        max_latency_ms: Maximum acceptable latency in milliseconds (default: from config or 2000)

    Example:
        evaluator = LatencyEvaluator(max_latency_ms=2000)
        result = await evaluator.evaluate(test_case, response)
        if result.passed:
            print(f"Response time: {response.latency_ms}ms (within {evaluator.max_latency_ms}ms)")
    """

    name = "latency"

    def __init__(self, max_latency_ms: int | None = None) -> None:
        """Initialize LatencyEvaluator.

        Args:
            max_latency_ms: Maximum acceptable latency in ms (default: from config or 2000)

        Raises:
            ValueError: If max_latency_ms is not positive
        """
        # Import here to avoid circular dependency
        from akr_evals.core.config import load_config

        if max_latency_ms is None:
            # Load from config
            config = load_config()
            max_latency_ms = config.thresholds.max_latency_ms

        if max_latency_ms <= 0:
            raise ValueError(f"max_latency_ms must be positive, got {max_latency_ms}")

        self.max_latency_ms = max_latency_ms

    async def evaluate(
        self,
        test_case: TestCase,  # noqa: ARG002
        response: AKRResponse,
    ) -> EvaluatorResult:
        """Check if response latency is within acceptable bounds.

        Args:
            test_case: Test case (not used for latency evaluation)
            response: AKR response with latency_ms field

        Returns:
            EvaluatorResult with:
            - passed=True if latency_ms <= max_latency_ms
            - score based on how much faster than threshold (1.0 for instant, decreases linearly)
            - details with actual latency, max threshold, and percentage used

        Note:
            latency_ms validation (non-negative) is handled by Pydantic schema (AKRResponse)
        """
        latency_ms = response.latency_ms
        passed = latency_ms <= self.max_latency_ms

        # Calculate score: 1.0 for instant response, decreases linearly to 0 at threshold
        # Scores can go negative if over threshold, but we cap at 0
        if latency_ms <= self.max_latency_ms:
            # Under or at threshold: score from 1.0 (instant) to 0.0 (at threshold)
            score = max(0.0, 1.0 - (latency_ms / self.max_latency_ms))
        else:
            # Over threshold: negative score capped at 0.0
            score = 0.0

        # Calculate percentage of threshold used
        # SECURITY: Safe division since max_latency_ms is validated > 0 in __init__
        # Cap percentage at reasonable max to prevent overflow in extremely slow responses
        percentage_used = min((latency_ms / self.max_latency_ms) * 100, 999999.9)

        return EvaluatorResult(
            evaluator_name=self.name,
            passed=passed,
            score=score,
            details={
                "latency_ms": latency_ms,
                "max_latency_ms": self.max_latency_ms,
                "percentage_used": round(percentage_used, 1),
            },
        )
