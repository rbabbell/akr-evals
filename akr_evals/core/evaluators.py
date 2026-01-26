"""Evaluator implementations for AKR response evaluation."""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from akr_evals.core.schemas import AKRResponse, EvaluatorResult, JudgeScore, TestCase
from akr_evals.observability.langfuse import observe

if TYPE_CHECKING:
    from akr_evals.llm import LLMClient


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
            # Try exact match first
            if self._is_word_in_text(entity_lower, answer_lower):
                found.append(entity)
            # If exact match fails, try keyword-based matching for multi-word entities
            elif self._entity_keywords_present(entity_lower, answer_lower):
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

    def _entity_keywords_present(self, entity: str, text: str) -> bool:
        """Check if all keywords from a multi-word entity appear in text.

        This provides fuzzy matching for entities like "IDE setup" to match
        "Set up your IDE" by checking that both "IDE" and "setup" appear.

        Args:
            entity: Entity phrase (already lowercased)
            text: Text to search in (already lowercased)

        Returns:
            True if all significant keywords from entity appear in text
        """
        import re

        # Split entity into keywords (skip common stop words)
        stop_words = {"the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with", "by"}
        keywords = [word for word in entity.split() if word not in stop_words and len(word) >= 3]

        # If no keywords after filtering, return False
        if not keywords:
            return False

        # Check if all keywords appear in text
        for keyword in keywords:
            if not self._is_word_in_text(keyword, text):
                return False

        return True

    def _is_word_in_text(self, word: str, text: str) -> bool:
        """Check if word appears in text with word boundaries and plural/singular flexibility.

        This prevents partial matches like "setup" matching "setuptools".
        Handles special characters like "C++" correctly.
        Also handles plural/singular variations (e.g., "error" matches "errors").

        Args:
            word: Word to search for (already lowercased)
            text: Text to search in (already lowercased)

        Returns:
            True if word appears as a complete word in text (with plural flexibility)
        """
        import re

        # First try exact match
        if self._exact_word_match(word, text):
            return True

        # If exact match fails, try plural/singular variations for the last word
        # This handles cases like "500 error" matching "500 errors"
        words = word.split()
        if len(words) > 0:
            last_word = words[-1]

            # Generate variations (singular <-> plural)
            variations = self._generate_word_variations(last_word)

            for variation in variations:
                # Rebuild the phrase with the variation
                if len(words) == 1:
                    variant_phrase = variation
                else:
                    variant_phrase = ' '.join(words[:-1] + [variation])

                if self._exact_word_match(variant_phrase, text):
                    return True

        return False

    def _exact_word_match(self, word: str, text: str) -> bool:
        """Check for exact word match with word boundaries.

        Args:
            word: Word/phrase to search for (already lowercased)
            text: Text to search in (already lowercased)

        Returns:
            True if exact match found with word boundaries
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

    def _generate_word_variations(self, word: str) -> list[str]:
        """Generate plural/singular variations of a word.

        Args:
            word: Word to generate variations for (already lowercased)

        Returns:
            List of variations (may include original)
        """
        variations = []

        # Common plural patterns
        if word.endswith('s') and len(word) > 1:
            # Try removing 's' for singular
            variations.append(word[:-1])

            # Handle 'es' endings (e.g., "boxes" -> "box")
            if word.endswith('es') and len(word) > 2:
                variations.append(word[:-2])

            # Handle 'ies' endings (e.g., "queries" -> "query")
            if word.endswith('ies') and len(word) > 3:
                variations.append(word[:-3] + 'y')
        else:
            # Try adding 's' for plural
            variations.append(word + 's')

            # Handle 'y' endings (e.g., "query" -> "queries")
            if word.endswith('y') and len(word) > 1:
                variations.append(word[:-1] + 'ies')

            # Handle words that might need 'es' (e.g., "box" -> "boxes")
            if word.endswith(('x', 'ch', 'sh', 's', 'z')):
                variations.append(word + 'es')

        return variations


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


class LLMJudgeEvaluator(Evaluator):
    """Evaluator that uses an LLM to judge response quality.

    This evaluator leverages a large language model to assess responses on three
    dimensions: accuracy, completeness, and helpfulness. It provides detailed
    reasoning for each score and identifies specific issues.

    The LLM judge uses a continuous scoring scale (0.0-1.0) for each dimension,
    which is more reliable than discrete Likert scales. Pass/fail is determined
    by configurable thresholds for each dimension.

    Features:
    - Structured outputs via Instructor (guaranteed JudgeScore format)
    - Cost tracking per evaluation call
    - Automatic retries with exponential backoff (handled by LLMClient)
    - Threshold-based pass/fail from config
    - Detailed reasoning and error identification

    Args:
        llm_client: LLMClient instance for calling the judge model
                   (optional, creates default if None)
        min_accuracy: Minimum accuracy score required (default: from config)
        min_completeness: Minimum completeness score required (default: from config)
        min_helpfulness: Minimum helpfulness score required (default: from config)

    Example:
        from akr_evals.llm import LLMClient

        client = LLMClient(model="gpt-4o", temperature=0.0)
        evaluator = LLMJudgeEvaluator(llm_client=client)
        result = await evaluator.evaluate(test_case, response)

        if result.passed:
            print(f"Quality score: {result.score:.2f}")
            print(f"Cost: ${result.details['cost_usd']:.4f}")
    """

    name = "llm_judge"

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        min_accuracy: float | None = None,
        min_completeness: float | None = None,
        min_helpfulness: float | None = None,
    ) -> None:
        """Initialize LLMJudgeEvaluator.

        Args:
            llm_client: LLMClient instance (default: creates new client with config defaults)
            min_accuracy: Minimum accuracy score 0.0-1.0 (default: from config)
            min_completeness: Minimum completeness score 0.0-1.0 (default: from config)
            min_helpfulness: Minimum helpfulness score 0.0-1.0 (default: from config)

        Raises:
            ValueError: If any threshold is not between 0.0 and 1.0
        """
        # Import here to avoid circular dependency
        from akr_evals.core.config import load_config
        from akr_evals.llm import LLMClient

        # Load config for defaults
        config = load_config()

        # Set LLM client (create default if not provided)
        if llm_client is None:
            llm_client = LLMClient()
        self.llm_client = llm_client

        # Set thresholds from config or parameters
        # Note: JudgeScore schema uses continuous 0.0-1.0 scale, not 1-5 Likert
        # Config thresholds should be 0.0-1.0 (e.g., 0.7 = 70%)
        self.min_accuracy = (
            min_accuracy if min_accuracy is not None else config.thresholds.min_accuracy
        )
        self.min_completeness = (
            min_completeness if min_completeness is not None else config.thresholds.min_completeness
        )
        self.min_helpfulness = (
            min_helpfulness if min_helpfulness is not None else config.thresholds.min_helpfulness
        )

        # Validate thresholds
        for threshold_name, threshold_value in [
            ("min_accuracy", self.min_accuracy),
            ("min_completeness", self.min_completeness),
            ("min_helpfulness", self.min_helpfulness),
        ]:
            if not 0.0 <= threshold_value <= 1.0:
                raise ValueError(
                    f"{threshold_name} must be between 0.0 and 1.0, got {threshold_value}"
                )

    @observe(name="llm_judge_evaluate")
    async def evaluate(self, test_case: TestCase, response: AKRResponse) -> EvaluatorResult:
        """Evaluate response quality using LLM judge.

        Args:
            test_case: Test case with reference answer and expected behavior
            response: AKR response to evaluate

        Returns:
            EvaluatorResult with:
            - passed: True if all dimensions meet thresholds
            - score: Average of three dimension scores (0.0-1.0)
            - details: Judge scores, reasoning, cost, tokens, and threshold comparison

        Raises:
            RuntimeError: If LLM call fails after all retries (propagated from LLMClient)
        """
        from akr_evals.llm import JUDGE_SYSTEM_PROMPT, build_judge_prompt

        # Build prompt with length validation
        try:
            prompt = build_judge_prompt(test_case, response)
        except ValueError as e:
            # SECURITY: Prompt exceeds length limits - reject before LLM call to avoid costs
            return EvaluatorResult(
                evaluator_name=self.name,
                passed=False,
                score=0.0,
                details={
                    "error": "Judge prompt validation failed",
                    "error_message": str(e),
                    "min_accuracy": self.min_accuracy,
                    "min_completeness": self.min_completeness,
                    "min_helpfulness": self.min_helpfulness,
                },
            )

        # Call LLM with retry logic (handled by LLMClient)
        # Retry on transient failures with exponential backoff (1s, 2s, 4s)
        try:
            llm_response = await self.llm_client.complete(
                prompt=prompt,
                response_model=JudgeScore,
                system_prompt=JUDGE_SYSTEM_PROMPT,
            )
        except Exception as e:
            # LLM call failed after all retries
            # Return failed evaluation with error details
            return EvaluatorResult(
                evaluator_name=self.name,
                passed=False,
                score=0.0,
                details={
                    "error": "LLM judge call failed",
                    "error_message": str(e),
                    "min_accuracy": self.min_accuracy,
                    "min_completeness": self.min_completeness,
                    "min_helpfulness": self.min_helpfulness,
                },
            )

        # Extract judge score from LLMResponse
        judge_score: JudgeScore = llm_response.content

        # Determine pass/fail based on thresholds
        # All dimensions must meet their minimum thresholds
        passed = (
            judge_score.accuracy_score >= self.min_accuracy
            and judge_score.completeness_score >= self.min_completeness
            and judge_score.helpfulness_score >= self.min_helpfulness
        )

        # Calculate average score (same as JudgeScore.average property)
        score = judge_score.average

        # Build detailed results
        details = {
            # Judge scores (0.0-1.0 continuous scale)
            "accuracy_score": judge_score.accuracy_score,
            "completeness_score": judge_score.completeness_score,
            "helpfulness_score": judge_score.helpfulness_score,
            "average_score": score,
            # Reasoning per dimension
            "accuracy_reasoning": judge_score.accuracy_reasoning,
            "completeness_reasoning": judge_score.completeness_reasoning,
            "helpfulness_reasoning": judge_score.helpfulness_reasoning,
            # Specific issues identified
            "factual_errors": judge_score.factual_errors,
            "missing_aspects": judge_score.missing_aspects,
            # Thresholds for comparison
            "min_accuracy": self.min_accuracy,
            "min_completeness": self.min_completeness,
            "min_helpfulness": self.min_helpfulness,
            # Threshold checks per dimension
            "accuracy_passed": judge_score.accuracy_score >= self.min_accuracy,
            "completeness_passed": judge_score.completeness_score >= self.min_completeness,
            "helpfulness_passed": judge_score.helpfulness_score >= self.min_helpfulness,
            # Cost tracking
            "input_tokens": llm_response.input_tokens,
            "output_tokens": llm_response.output_tokens,
            "cost_usd": llm_response.cost_usd,
            "model": llm_response.model,
        }

        return EvaluatorResult(
            evaluator_name=self.name,
            passed=passed,
            score=score,
            details=details,
        )


class CompositeEvaluator(Evaluator):
    """Composite evaluator that runs multiple evaluators and aggregates results.

    This evaluator orchestrates multiple sub-evaluators, collecting their individual
    results and computing a weighted overall score. It supports both sequential and
    parallel execution modes.

    The overall pass/fail can be configured to either:
    - Require all sub-evaluators to pass (strict mode, default)
    - Require weighted score >= threshold (lenient mode)

    Features:
    - Weighted score aggregation (configurable weights per evaluator)
    - Sequential or parallel execution
    - Individual evaluator error handling (continues on failure)
    - Collects all sub-evaluator results for detailed analysis

    Args:
        evaluators: List of (Evaluator, weight) tuples
        pass_mode: "all" (all must pass) or "threshold" (weighted score >= min_score)
        min_score: Minimum weighted score for pass in threshold mode (default: 0.7)
        parallel: Run evaluators in parallel if True, sequential if False (default: False)

    Example:
        evaluators = [
            (RouteEvaluator(), 0.20),
            (EntityEvaluator(), 0.15),
            (LatencyEvaluator(), 0.05),
            (LLMJudgeEvaluator(), 0.60),
        ]
        composite = CompositeEvaluator(evaluators, pass_mode="all")
        result = await composite.evaluate(test_case, response)

        # Check overall result
        if result.passed:
            print(f"Overall score: {result.score:.2f}")

        # Check individual results
        for sub_result in result.details["evaluator_results"]:
            print(f"{sub_result['evaluator_name']}: {sub_result['passed']}")
    """

    name = "composite"

    def __init__(
        self,
        evaluators: list[tuple[Evaluator, float]],
        pass_mode: str = "all",  # noqa: S107
        min_score: float = 0.7,
        parallel: bool = False,
    ) -> None:
        """Initialize CompositeEvaluator.

        Args:
            evaluators: List of (Evaluator, weight) tuples
            pass_mode: "all" (all must pass) or "threshold" (weighted score >= min_score)
            min_score: Minimum weighted score for pass in threshold mode (0.0-1.0)
            parallel: Run evaluators in parallel if True

        Raises:
            ValueError: If evaluators list is empty
            ValueError: If weights don't sum to 1.0 (within tolerance)
            ValueError: If pass_mode is invalid
            ValueError: If min_score not in [0.0, 1.0]
        """
        if not evaluators:
            raise ValueError("evaluators list cannot be empty")

        # Validate weights sum to 1.0 (within tolerance for floating point)
        total_weight = sum(weight for _, weight in evaluators)
        if not (0.99 <= total_weight <= 1.01):
            raise ValueError(
                f"Evaluator weights must sum to 1.0, got {total_weight:.4f}. "
                f"Individual weights: {[(e.name, w) for e, w in evaluators]}"
            )

        # Validate pass_mode
        if pass_mode not in ("all", "threshold"):
            raise ValueError(f"pass_mode must be 'all' or 'threshold', got '{pass_mode}'")

        # Validate min_score
        if not 0.0 <= min_score <= 1.0:
            raise ValueError(f"min_score must be between 0.0 and 1.0, got {min_score}")

        self.evaluators = evaluators
        self.pass_mode = pass_mode
        self.min_score = min_score
        self.parallel = parallel

    async def evaluate(self, test_case: TestCase, response: AKRResponse) -> EvaluatorResult:
        """Run all sub-evaluators and aggregate results.

        Args:
            test_case: Test case with expected behavior
            response: AKR response to evaluate

        Returns:
            EvaluatorResult with:
            - passed: Based on pass_mode (all pass or weighted score >= threshold)
            - score: Weighted average of sub-evaluator scores
            - details: All sub-evaluator results, weights, pass_mode info
        """
        if self.parallel:
            # Run evaluators in parallel with asyncio.gather
            tasks = [evaluator.evaluate(test_case, response) for evaluator, _ in self.evaluators]
            results = await asyncio.gather(*tasks, return_exceptions=True)
        else:
            # Run evaluators sequentially
            results = []
            for evaluator, _ in self.evaluators:
                try:
                    result = await evaluator.evaluate(test_case, response)
                    results.append(result)
                except Exception as e:
                    # Create failed result for this evaluator
                    results.append(
                        EvaluatorResult(
                            evaluator_name=evaluator.name,
                            passed=False,
                            score=0.0,
                            details={"error": str(e)},
                        )
                    )

        # Process results (convert exceptions to failed results for parallel mode)
        processed_results: list[EvaluatorResult] = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                # Parallel mode caught an exception - create failed result
                evaluator_name = self.evaluators[i][0].name
                processed_results.append(
                    EvaluatorResult(
                        evaluator_name=evaluator_name,
                        passed=False,
                        score=0.0,
                        details={"error": str(result)},
                    )
                )
            else:
                processed_results.append(result)

        # Calculate weighted score
        weighted_score = sum(
            result.score * weight
            for result, (_, weight) in zip(processed_results, self.evaluators, strict=True)
        )

        # Determine overall pass based on mode
        if self.pass_mode == "all":  # noqa: S105
            # All sub-evaluators must pass
            passed = all(result.passed for result in processed_results)
        else:  # threshold mode
            # Weighted score must be >= min_score
            passed = weighted_score >= self.min_score

        # Build detailed results
        details = {
            "evaluator_results": [
                {
                    "evaluator_name": result.evaluator_name,
                    "passed": result.passed,
                    "score": result.score,
                    "weight": weight,
                    "weighted_score": result.score * weight,
                    "details": result.details,
                }
                for result, (_, weight) in zip(processed_results, self.evaluators, strict=True)
            ],
            "weighted_score": weighted_score,
            "pass_mode": self.pass_mode,
            "min_score": self.min_score,
            "all_passed": all(result.passed for result in processed_results),
            "failed_evaluators": [
                result.evaluator_name for result in processed_results if not result.passed
            ],
        }

        return EvaluatorResult(
            evaluator_name=self.name,
            passed=passed,
            score=weighted_score,
            details=details,
        )


def build_default_evaluator(
    llm_client: LLMClient | None = None,
) -> CompositeEvaluator:
    """Build the default composite evaluator with standard weights.

    Creates a CompositeEvaluator with all four standard evaluators:
    - RouteEvaluator (20% weight)
    - EntityEvaluator (15% weight)
    - LatencyEvaluator (5% weight)
    - LLMJudgeEvaluator (60% weight)

    Weights are loaded from config and can be overridden via environment variables.

    Args:
        llm_client: LLMClient instance for LLMJudgeEvaluator (optional, creates default if None)

    Returns:
        CompositeEvaluator configured with default weights in "all" pass mode

    Example:
        # Use defaults from config
        evaluator = build_default_evaluator()

        # Use custom LLM client
        from akr_evals.llm import LLMClient
        client = LLMClient(model="gpt-4o-mini", temperature=0.0)
        evaluator = build_default_evaluator(llm_client=client)

        # Evaluate response
        result = await evaluator.evaluate(test_case, response)
    """
    from akr_evals.core.config import load_config

    config = load_config()

    # Create individual evaluators
    route_evaluator = RouteEvaluator()
    entity_evaluator = EntityEvaluator()
    latency_evaluator = LatencyEvaluator()
    llm_judge_evaluator = LLMJudgeEvaluator(llm_client=llm_client)

    # Build composite with weights from config
    evaluators = [
        (route_evaluator, config.evaluation.weight_route),
        (entity_evaluator, config.evaluation.weight_entity),
        (latency_evaluator, config.evaluation.weight_latency),
        (llm_judge_evaluator, config.evaluation.weight_llm_judge),
    ]

    return CompositeEvaluator(
        evaluators=evaluators,
        pass_mode="all",  # noqa: S106 - All evaluators must pass for overall pass
        parallel=False,  # Sequential execution by default (LLM judge is expensive)
    )
