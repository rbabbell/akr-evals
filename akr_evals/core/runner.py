"""Evaluation runner for orchestrating the full evaluation pipeline."""

import asyncio
import uuid
from collections.abc import Callable
from datetime import UTC, datetime

import httpx
import structlog

from akr_evals.core.config import Settings, load_config
from akr_evals.core.dataset import DatasetManager
from akr_evals.core.evaluators import Evaluator, build_default_evaluator
from akr_evals.core.results import ResultsManager
from akr_evals.core.schemas import (
    AKRResponse,
    CategoryStats,
    EvaluatorResult,
    RunSummary,
    TestCase,
    TestResult,
)
from akr_evals.observability.langfuse import (
    clear_trace_context,
    flush,
    init_langfuse,
    set_trace_context,
)

logger = structlog.get_logger()


class EvalRunnerError(Exception):
    """Base exception for EvalRunner."""

    pass


class AKRClientError(EvalRunnerError):
    """Raised when AKR client fails."""

    pass


class EvalRunner:
    """Orchestrates the full evaluation pipeline.

    The EvalRunner coordinates all components of the evaluation system:
    - Loads test datasets
    - Queries the AKR endpoint
    - Runs evaluators on responses
    - Stores results in DuckDB
    - Provides progress reporting

    Features:
    - Parallel execution with configurable concurrency
    - Graceful error handling (continues on individual test failures)
    - Progress reporting via callbacks
    - Comprehensive result aggregation
    """

    def __init__(
        self,
        akr_url: str,
        dataset_manager: DatasetManager | None = None,
        evaluator: Evaluator | None = None,
        results_manager: ResultsManager | None = None,
        config: Settings | None = None,
        http_timeout: float = 30.0,
    ) -> None:
        """Initialize EvalRunner with dependencies.

        Args:
            akr_url: URL of the AKR endpoint (e.g., "http://localhost:8080/query")
            dataset_manager: Manager for loading test datasets. If None, creates default.
            evaluator: Evaluator to use. If None, uses build_default_evaluator().
            results_manager: Manager for storing results. If None, creates default.
            config: Configuration settings. If None, loads from default.yaml.
            http_timeout: Timeout for HTTP requests in seconds (default 30.0)

        Raises:
            ValueError: If http_timeout is not in valid range (1-300 seconds)
        """
        # SECURITY: Validate HTTP timeout is within safe bounds
        if not 1.0 <= http_timeout <= 300.0:
            raise ValueError(f"HTTP timeout must be between 1 and 300 seconds, got {http_timeout}")

        self.akr_url = akr_url
        self.http_timeout = http_timeout

        # Load config
        self.config = config if config is not None else load_config()

        # Initialize dependencies with defaults if not provided
        self.dataset_manager = dataset_manager if dataset_manager is not None else DatasetManager()
        self.evaluator = evaluator if evaluator is not None else build_default_evaluator()
        self.results_manager = results_manager if results_manager is not None else ResultsManager()

        # Initialize LangFuse observability
        init_langfuse(
            public_key=self.config.langfuse_public_key,
            secret_key=self.config.langfuse_secret_key,
            enabled=self.config.langfuse.enabled,
        )

        logger.info(
            "eval_runner_initialized",
            akr_url=akr_url,
            concurrency=self.config.evaluation.concurrency,
            timeout=http_timeout,
        )

    async def _query_akr(
        self,
        query: str,
        golden_answer: str | None = None,
        expected_route: str | None = None,
        expected_entities: list[str] | None = None,
    ) -> AKRResponse:
        """Query the AKR endpoint.

        Args:
            query: User query to send to AKR
            golden_answer: Optional golden answer for Mock AKR controlled testing
            expected_route: Optional expected route for Mock AKR controlled testing
            expected_entities: Optional expected entities for Mock AKR entity-aware degradation

        Returns:
            AKRResponse with answer, route, confidence, sources, latency

        Raises:
            AKRClientError: If AKR request fails or query exceeds length limit
        """
        # SECURITY: Validate query length to prevent resource issues
        max_query_length = 10000  # 10K chars should be more than enough
        if len(query) > max_query_length:
            msg = f"Query length ({len(query)}) exceeds maximum ({max_query_length})"
            logger.error("query_too_long", query_length=len(query), max_length=max_query_length)
            raise AKRClientError(msg)

        start_time = datetime.now(UTC)

        try:
            # Build request payload
            payload = {"query": query}
            if golden_answer is not None:
                payload["golden_answer"] = golden_answer
            if expected_route is not None:
                payload["expected_route"] = expected_route
            if expected_entities is not None:
                payload["expected_entities"] = expected_entities

            async with httpx.AsyncClient(timeout=self.http_timeout) as client:
                response = await client.post(
                    self.akr_url,
                    json=payload,
                )
                response.raise_for_status()

                # Calculate latency
                end_time = datetime.now(UTC)
                latency_ms = int((end_time - start_time).total_seconds() * 1000)

                # Parse response
                data = response.json()

                # Build AKRResponse
                return AKRResponse(
                    answer=data.get("answer", ""),
                    route=data.get("route", ""),
                    confidence=data.get("confidence", 0.0),
                    sources=data.get("sources", []),
                    latency_ms=latency_ms,
                )

        except httpx.TimeoutException as e:
            msg = f"AKR request timed out after {self.http_timeout}s"
            logger.error("akr_timeout", query=query[:100], timeout=self.http_timeout)
            raise AKRClientError(msg) from e
        except httpx.HTTPStatusError as e:
            msg = f"AKR returned error status: {e.response.status_code}"
            logger.error("akr_http_error", query=query[:100], status_code=e.response.status_code)
            raise AKRClientError(msg) from e
        except Exception as e:
            msg = f"AKR request failed: {e}"
            logger.error("akr_error", query=query[:100], error=str(e))
            raise AKRClientError(msg) from e

    async def _evaluate_one(self, test_case: TestCase, run_id: str) -> TestResult:
        """Evaluate a single test case.

        Args:
            test_case: Test case to evaluate
            run_id: ID of the current evaluation run

        Returns:
            TestResult with all evaluation details

        Note:
            This method handles all exceptions gracefully and returns a TestResult
            even if the evaluation fails. Errors are captured in the result details.
        """
        timestamp = datetime.now(UTC)

        # Set trace context for LangFuse observability
        set_trace_context(run_id=run_id, test_case_id=test_case.id)

        try:
            # Query AKR (pass reference answer, expected route, and expected entities for Mock AKR controlled testing)
            response = await self._query_akr(
                test_case.query,
                test_case.reference_answer,
                test_case.expected_route,
                test_case.expected_entities,
            )

            # Run evaluator
            evaluator_result = await self.evaluator.evaluate(test_case, response)

            # Extract judge score if available (from composite evaluator details)
            judge_score = None
            judge_input_tokens = 0
            judge_output_tokens = 0
            judge_cost_usd = 0.0

            if "evaluator_results" in evaluator_result.details:
                # Find LLM judge result
                for individual in evaluator_result.details["evaluator_results"]:
                    if individual.get("evaluator_name") == "llm_judge":
                        judge_details = individual.get("details", {})

                        # Build JudgeScore object from the details
                        if "accuracy_score" in judge_details:
                            from akr_evals.core.schemas import JudgeScore
                            judge_score = JudgeScore(
                                accuracy_score=judge_details["accuracy_score"],
                                completeness_score=judge_details["completeness_score"],
                                helpfulness_score=judge_details["helpfulness_score"],
                                accuracy_reasoning=judge_details.get("accuracy_reasoning", ""),
                                completeness_reasoning=judge_details.get("completeness_reasoning", ""),
                                helpfulness_reasoning=judge_details.get("helpfulness_reasoning", ""),
                                factual_errors=judge_details.get("factual_errors", []),
                                missing_aspects=judge_details.get("missing_aspects", []),
                            )

                        # Extract token and cost info
                        if "input_tokens" in judge_details:
                            judge_input_tokens = judge_details["input_tokens"]
                        if "output_tokens" in judge_details:
                            judge_output_tokens = judge_details["output_tokens"]
                        if "cost_usd" in judge_details:
                            judge_cost_usd = judge_details["cost_usd"]
                        break

            # Build TestResult
            return TestResult(
                test_case_id=test_case.id,
                run_id=run_id,
                timestamp=timestamp,
                akr_response=response,
                evaluator_results=[evaluator_result],
                judge_score=judge_score,
                passed=evaluator_result.passed,
                overall_score=evaluator_result.score,
                judge_input_tokens=judge_input_tokens,
                judge_output_tokens=judge_output_tokens,
                judge_cost_usd=judge_cost_usd,
            )

        except Exception as e:
            # Create error result
            logger.error(
                "test_case_evaluation_failed",
                test_case_id=test_case.id,
                run_id=run_id,
                error=str(e),
            )

            # Create a minimal error response
            error_response = AKRResponse(
                answer="",
                route="",
                confidence=0.0,
                sources=[],
                latency_ms=0,
            )

            # Create failed evaluator result
            error_evaluator_result = EvaluatorResult(
                evaluator_name="error",
                passed=False,
                score=0.0,
                details={"error": str(e), "error_type": type(e).__name__},
            )

            return TestResult(
                test_case_id=test_case.id,
                run_id=run_id,
                timestamp=timestamp,
                akr_response=error_response,
                evaluator_results=[error_evaluator_result],
                judge_score=None,
                passed=False,
                overall_score=0.0,
                judge_input_tokens=0,
                judge_output_tokens=0,
                judge_cost_usd=0.0,
            )

        finally:
            # Clear trace context after evaluation to prevent leakage
            clear_trace_context()

    async def _evaluate_with_semaphore(
        self,
        test_case: TestCase,
        run_id: str,
        semaphore: asyncio.Semaphore,
        progress_callback: Callable[[int, int], None] | None = None,
        completed_count: list[int] | None = None,
        total_count: int = 0,
    ) -> TestResult:
        """Evaluate a test case with semaphore for concurrency control.

        Args:
            test_case: Test case to evaluate
            run_id: ID of the current evaluation run
            semaphore: Semaphore for controlling concurrency
            progress_callback: Optional callback(completed, total) for progress updates
            completed_count: Mutable list with single element for tracking completed count
            total_count: Total number of test cases

        Returns:
            TestResult from evaluation
        """
        async with semaphore:
            result = await self._evaluate_one(test_case, run_id)

            # Update progress
            if completed_count is not None and progress_callback is not None:
                completed_count[0] += 1
                progress_callback(completed_count[0], total_count)

            return result

    def _calculate_summary(
        self,
        run_id: str,
        dataset_version: str,
        config_name: str,
        mock_mode: str,
        started_at: datetime,
        completed_at: datetime,
        results: list[TestResult],
    ) -> RunSummary:
        """Calculate RunSummary from TestResults.

        Args:
            run_id: Unique run identifier
            dataset_version: Version of dataset used
            config_name: Configuration name
            mock_mode: Mock AKR mode
            started_at: Run start time
            completed_at: Run completion time
            results: List of all test results

        Returns:
            RunSummary with aggregated statistics
        """
        # Count totals
        total_count = len(results)
        passed_count = sum(1 for r in results if r.passed)
        failed_count = sum(
            1 for r in results if not r.passed and r.evaluator_results[0].evaluator_name != "error"
        )
        error_count = sum(1 for r in results if r.evaluator_results[0].evaluator_name == "error")

        # Calculate averages (only from successful evaluations)
        successful_results = [
            r for r in results if r.evaluator_results[0].evaluator_name != "error"
        ]

        if successful_results:
            # Calculate judge score averages
            judge_scores = [r.judge_score for r in successful_results if r.judge_score is not None]

            if judge_scores:
                avg_accuracy = sum(s.accuracy_score for s in judge_scores) / len(judge_scores)
                avg_completeness = sum(s.completeness_score for s in judge_scores) / len(
                    judge_scores
                )
                avg_helpfulness = sum(s.helpfulness_score for s in judge_scores) / len(judge_scores)
            else:
                avg_accuracy = 0.0
                avg_completeness = 0.0
                avg_helpfulness = 0.0

            avg_overall_score = sum(r.overall_score for r in successful_results) / len(
                successful_results
            )
        else:
            avg_accuracy = 0.0
            avg_completeness = 0.0
            avg_helpfulness = 0.0
            avg_overall_score = 0.0

        # Calculate category stats
        category_stats: dict[str, CategoryStats] = {}

        # Group results by category (extract from test_case_id prefix)
        for result in results:
            # Extract category from test_case_id (e.g., "onb_001" -> "onboarding")
            category_prefix = result.test_case_id.split("_")[0]
            category_map = {
                "onb": "onboarding",
                "dbg": "debugging",
                "arc": "architecture",
                "inc": "incidents",
                "pol": "policy",
            }
            category = category_map.get(category_prefix, "unknown")

            if category not in category_stats:
                category_stats[category] = {
                    "results": [],
                }

            category_stats[category]["results"].append(result)

        # Calculate stats per category
        by_category: dict[str, CategoryStats] = {}
        for category, data in category_stats.items():
            cat_results = data["results"]
            cat_total = len(cat_results)
            cat_passed = sum(1 for r in cat_results if r.passed)
            cat_failed = cat_total - cat_passed

            # Average score (only from successful evaluations)
            cat_successful = [
                r for r in cat_results if r.evaluator_results[0].evaluator_name != "error"
            ]
            cat_avg_score = (
                sum(r.overall_score for r in cat_successful) / len(cat_successful)
                if cat_successful
                else 0.0
            )

            by_category[category] = CategoryStats(
                total=cat_total,
                passed=cat_passed,
                failed=cat_failed,
                avg_score=cat_avg_score,
            )

        # Calculate total cost
        total_cost_usd = sum(r.judge_cost_usd for r in results)

        return RunSummary(
            run_id=run_id,
            dataset_version=dataset_version,
            config_name=config_name,
            mock_mode=mock_mode,
            started_at=started_at,
            completed_at=completed_at,
            total_count=total_count,
            passed_count=passed_count,
            failed_count=failed_count,
            error_count=error_count,
            avg_accuracy=avg_accuracy,
            avg_completeness=avg_completeness,
            avg_helpfulness=avg_helpfulness,
            avg_overall_score=avg_overall_score,
            by_category=by_category,
            total_cost_usd=total_cost_usd,
        )

    async def run(
        self,
        dataset_version: str,
        config_name: str = "default",
        mock_mode: str = "good",
        limit: int | None = None,
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> RunSummary:
        """Run evaluation on a dataset.

        Args:
            dataset_version: Version of dataset to evaluate (e.g., "v1")
            config_name: Name of configuration used (default: "default")
            mock_mode: Mock AKR mode (good/degraded/broken)
            limit: Optional limit on number of test cases to run (useful for testing)
            progress_callback: Optional callback(completed, total) for progress updates

        Returns:
            RunSummary with aggregated results

        Raises:
            EvalRunnerError: If evaluation fails
        """
        # Generate unique run ID
        run_id = f"run_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
        started_at = datetime.now(UTC)

        logger.info(
            "evaluation_run_started",
            run_id=run_id,
            dataset_version=dataset_version,
            config_name=config_name,
            mock_mode=mock_mode,
            limit=limit,
        )

        try:
            # Load dataset
            dataset = self.dataset_manager.load(dataset_version)
            test_cases = dataset.test_cases

            # Apply limit if specified
            if limit is not None and limit > 0:
                test_cases = test_cases[:limit]

            total_count = len(test_cases)

            logger.info(
                "dataset_loaded",
                run_id=run_id,
                version=dataset_version,
                test_count=total_count,
            )

            # Create semaphore for concurrency control
            semaphore = asyncio.Semaphore(self.config.evaluation.concurrency)

            # Track completed count for progress reporting
            completed_count = [0]

            # Run evaluations in parallel with semaphore
            tasks = [
                self._evaluate_with_semaphore(
                    test_case=tc,
                    run_id=run_id,
                    semaphore=semaphore,
                    progress_callback=progress_callback,
                    completed_count=completed_count,
                    total_count=total_count,
                )
                for tc in test_cases
            ]

            # Gather all results (don't fail if individual tests fail)
            results = await asyncio.gather(*tasks, return_exceptions=False)

            completed_at = datetime.now(UTC)

            logger.info(
                "evaluation_run_completed",
                run_id=run_id,
                total=total_count,
                passed=sum(1 for r in results if r.passed),
                failed=sum(1 for r in results if not r.passed),
                duration_seconds=(completed_at - started_at).total_seconds(),
            )

            # Calculate summary
            summary = self._calculate_summary(
                run_id=run_id,
                dataset_version=dataset_version,
                config_name=config_name,
                mock_mode=mock_mode,
                started_at=started_at,
                completed_at=completed_at,
                results=results,
            )

            # Store results in database
            self.results_manager.store_run(summary)
            self.results_manager.store_results(results)

            logger.info(
                "results_stored",
                run_id=run_id,
                total_cost_usd=summary.total_cost_usd,
            )

            # Flush LangFuse traces before returning
            flush()

            return summary

        except Exception as e:
            logger.error(
                "evaluation_run_failed",
                run_id=run_id,
                error=str(e),
                error_type=type(e).__name__,
            )
            raise EvalRunnerError(f"Evaluation run failed: {e}") from e
