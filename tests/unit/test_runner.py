"""Tests for evaluation runner."""

import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from akr_evals.core.config import Settings
from akr_evals.core.dataset import DatasetManager
from akr_evals.core.evaluators import Evaluator
from akr_evals.core.results import ResultsManager
from akr_evals.core.runner import AKRClientError, EvalRunner, EvalRunnerError
from akr_evals.core.schemas import (
    AKRResponse,
    EvaluatorResult,
    TestCase,
    TestDataset,
    TestResult,
)


class MockEvaluator(Evaluator):
    """Mock evaluator for testing."""

    name = "mock"

    def __init__(self, score: float = 1.0, passed: bool = True, should_fail: bool = False):
        """Initialize mock evaluator.

        Args:
            score: Score to return (0.0-1.0)
            passed: Whether evaluation passes
            should_fail: If True, raises exception during evaluate
        """
        self.score = score
        self.passed = passed
        self.should_fail = should_fail
        self.call_count = 0

    async def evaluate(self, test_case: TestCase, response: AKRResponse) -> EvaluatorResult:
        """Mock evaluate method."""
        self.call_count += 1

        if self.should_fail:
            raise RuntimeError("Mock evaluator failure")

        return EvaluatorResult(
            evaluator_name=self.name,
            passed=self.passed,
            score=self.score,
            details={"test_case_id": test_case.id},
        )


@pytest.fixture
def mock_config():
    """Create mock config."""
    config = MagicMock()
    config.evaluation = MagicMock()
    config.evaluation.concurrency = 10
    config.evaluation.timeout_seconds = 30
    return config


@pytest.fixture
def mock_dataset_manager():
    """Create mock dataset manager."""
    manager = MagicMock(spec=DatasetManager)

    # Create sample test cases
    test_cases = [
        TestCase(
            id="onb_001",
            category="onboarding",
            difficulty="easy",
            query="How do I setup my environment?",
            expected_route="doc",
            expected_entities=["setup", "environment"],
            reference_answer=(
                "To setup your environment, you need to install dependencies "
                "and configure your IDE."
            ),
            metadata={},
        ),
        TestCase(
            id="dbg_001",
            category="debugging",
            difficulty="medium",
            query="Why is my service crashing?",
            expected_route="troubleshooting",
            expected_entities=["service", "crash"],
            reference_answer=(
                "Common causes of service crashes include memory leaks, "
                "unhandled exceptions, and resource exhaustion."
            ),
            metadata={},
        ),
    ]

    dataset = TestDataset(
        version="v1",
        created_at=datetime.now(UTC),
        description="Test dataset",
        generator_model="gpt-4o",
        test_cases=test_cases,
    )

    manager.load.return_value = dataset
    return manager


@pytest.fixture
def mock_results_manager():
    """Create mock results manager."""
    manager = MagicMock(spec=ResultsManager)
    manager.store_run.return_value = None
    manager.store_results.return_value = None
    return manager


@pytest.fixture
def mock_evaluator():
    """Create mock evaluator."""
    return MockEvaluator(score=1.0, passed=True)


class TestEvalRunnerInit:
    """Tests for EvalRunner initialization."""

    def test_init_with_all_dependencies(
        self, mock_dataset_manager, mock_evaluator, mock_results_manager, mock_config
    ):
        """Test initialization with all dependencies provided."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            dataset_manager=mock_dataset_manager,
            evaluator=mock_evaluator,
            results_manager=mock_results_manager,
            config=mock_config,
            http_timeout=30.0,
        )

        assert runner.akr_url == "http://localhost:8080/query"
        assert runner.dataset_manager is mock_dataset_manager
        assert runner.evaluator is mock_evaluator
        assert runner.results_manager is mock_results_manager
        assert runner.config is mock_config
        assert runner.http_timeout == 30.0

    def test_init_with_defaults(self):
        """Test initialization with default dependencies."""
        runner = EvalRunner(akr_url="http://localhost:8080/query")

        assert runner.akr_url == "http://localhost:8080/query"
        assert isinstance(runner.dataset_manager, DatasetManager)
        assert isinstance(runner.evaluator, Evaluator)
        assert isinstance(runner.results_manager, ResultsManager)
        assert isinstance(runner.config, Settings)
        assert runner.http_timeout == 30.0

    def test_init_custom_timeout(self):
        """Test initialization with custom timeout."""
        runner = EvalRunner(akr_url="http://localhost:8080/query", http_timeout=60.0)

        assert runner.http_timeout == 60.0

    def test_init_rejects_timeout_too_low(self):
        """Test that initialization rejects timeout < 1 second."""
        with pytest.raises(ValueError, match="HTTP timeout must be between 1 and 300"):
            EvalRunner(akr_url="http://localhost:8080/query", http_timeout=0.5)

    def test_init_rejects_timeout_too_high(self):
        """Test that initialization rejects timeout > 300 seconds."""
        with pytest.raises(ValueError, match="HTTP timeout must be between 1 and 300"):
            EvalRunner(akr_url="http://localhost:8080/query", http_timeout=500.0)


class TestQueryAKR:
    """Tests for AKR query method."""

    @pytest.mark.asyncio
    async def test_query_akr_success(self, mock_config):
        """Test successful AKR query."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            config=mock_config,
        )

        # Mock httpx response
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "answer": "Test answer",
            "route": "doc",
            "confidence": 0.95,
            "sources": ["source1"],
            "entities": ["entity1"],
        }
        mock_response.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient") as mock_client:
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.return_value = mock_response

            response = await runner._query_akr("Test query")

        assert response.answer == "Test answer"
        assert response.route == "doc"
        assert response.confidence == 0.95
        assert response.sources == ["source1"]
        assert response.latency_ms >= 0

    @pytest.mark.asyncio
    async def test_query_akr_timeout(self, mock_config):
        """Test AKR query timeout."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            config=mock_config,
            http_timeout=1.0,
        )

        with patch("httpx.AsyncClient") as mock_client:
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.side_effect = httpx.TimeoutException("Timeout")

            with pytest.raises(AKRClientError, match="timed out"):
                await runner._query_akr("Test query")

    @pytest.mark.asyncio
    async def test_query_akr_http_error(self, mock_config):
        """Test AKR query HTTP error."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            config=mock_config,
        )

        with patch("httpx.AsyncClient") as mock_client:
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance

            mock_response = MagicMock()
            mock_response.status_code = 500
            error = httpx.HTTPStatusError(
                "Server error", request=MagicMock(), response=mock_response
            )
            mock_client_instance.post.side_effect = error

            with pytest.raises(AKRClientError, match="error status"):
                await runner._query_akr("Test query")

    @pytest.mark.asyncio
    async def test_query_akr_generic_error(self, mock_config):
        """Test AKR query generic error."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            config=mock_config,
        )

        with patch("httpx.AsyncClient") as mock_client:
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.side_effect = Exception("Network error")

            with pytest.raises(AKRClientError, match="request failed"):
                await runner._query_akr("Test query")

    @pytest.mark.asyncio
    async def test_query_akr_rejects_excessively_long_query(self, mock_config):
        """Test that extremely long queries are rejected."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            config=mock_config,
        )

        # Create query > 10K chars
        long_query = "x" * 10001

        with pytest.raises(AKRClientError, match="Query length .* exceeds maximum"):
            await runner._query_akr(long_query)

    @pytest.mark.asyncio
    async def test_query_akr_accepts_query_at_exact_limit(self, mock_config):
        """Test that query at exactly 10K chars is accepted."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            config=mock_config,
        )

        # Create query at exactly 10K chars
        query_at_limit = "x" * 10000

        # Mock httpx response
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "answer": "Test answer",
            "route": "doc",
            "confidence": 0.95,
            "sources": ["source1"],
        }
        mock_response.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient") as mock_client:
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_client_instance.post.return_value = mock_response

            # Should NOT raise exception
            response = await runner._query_akr(query_at_limit)
            assert response.answer == "Test answer"


class TestEvaluateOne:
    """Tests for single test case evaluation."""

    @pytest.mark.asyncio
    async def test_evaluate_one_success(
        self, mock_dataset_manager, mock_evaluator, mock_results_manager, mock_config
    ):
        """Test successful evaluation of single test case."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            dataset_manager=mock_dataset_manager,
            evaluator=mock_evaluator,
            results_manager=mock_results_manager,
            config=mock_config,
        )

        test_case = TestCase(
            id="onb_001",
            category="onboarding",
            difficulty="easy",
            query="Test query for environment setup and configuration",
            expected_route="doc",
            expected_entities=["test"],
            reference_answer=(
                "Test answer explaining how to setup and configure the development "
                "environment properly."
            ),
            metadata={},
        )

        # Mock AKR query
        with patch.object(runner, "_query_akr") as mock_query:
            mock_query.return_value = AKRResponse(
                answer="Test answer",
                route="doc",
                confidence=0.95,
                sources=["source1"],
                latency_ms=100,
            )

            result = await runner._evaluate_one(test_case, "run_001")

        assert isinstance(result, TestResult)
        assert result.test_case_id == "onb_001"
        assert result.run_id == "run_001"
        assert result.passed is True
        assert result.overall_score == 1.0
        assert mock_evaluator.call_count == 1

    @pytest.mark.asyncio
    async def test_evaluate_one_akr_failure(
        self, mock_dataset_manager, mock_evaluator, mock_results_manager, mock_config
    ):
        """Test evaluation when AKR query fails."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            dataset_manager=mock_dataset_manager,
            evaluator=mock_evaluator,
            results_manager=mock_results_manager,
            config=mock_config,
        )

        test_case = TestCase(
            id="onb_001",
            category="onboarding",
            difficulty="easy",
            query="Test query for environment setup and configuration",
            expected_route="doc",
            expected_entities=["test"],
            reference_answer=(
                "Test answer explaining how to setup and configure the development "
                "environment properly."
            ),
            metadata={},
        )

        # Mock AKR query failure
        with patch.object(runner, "_query_akr") as mock_query:
            mock_query.side_effect = AKRClientError("Connection failed")

            result = await runner._evaluate_one(test_case, "run_001")

        # Should return error result, not raise exception
        assert isinstance(result, TestResult)
        assert result.test_case_id == "onb_001"
        assert result.passed is False
        assert result.overall_score == 0.0
        assert result.evaluator_results[0].evaluator_name == "error"
        assert "Connection failed" in result.evaluator_results[0].details["error"]

    @pytest.mark.asyncio
    async def test_evaluate_one_evaluator_failure(
        self, mock_dataset_manager, mock_results_manager, mock_config
    ):
        """Test evaluation when evaluator fails."""
        failing_evaluator = MockEvaluator(should_fail=True)

        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            dataset_manager=mock_dataset_manager,
            evaluator=failing_evaluator,
            results_manager=mock_results_manager,
            config=mock_config,
        )

        test_case = TestCase(
            id="onb_001",
            category="onboarding",
            difficulty="easy",
            query="Test query for environment setup and configuration",
            expected_route="doc",
            expected_entities=["test"],
            reference_answer=(
                "Test answer explaining how to setup and configure the development "
                "environment properly."
            ),
            metadata={},
        )

        # Mock AKR query
        with patch.object(runner, "_query_akr") as mock_query:
            mock_query.return_value = AKRResponse(
                answer="Test answer",
                route="doc",
                confidence=0.95,
                sources=["source1"],
                latency_ms=100,
            )

            result = await runner._evaluate_one(test_case, "run_001")

        # Should return error result, not raise exception
        assert isinstance(result, TestResult)
        assert result.passed is False
        assert result.overall_score == 0.0
        assert result.evaluator_results[0].evaluator_name == "error"


class TestCalculateSummary:
    """Tests for summary calculation."""

    def test_calculate_summary_all_pass(
        self, mock_dataset_manager, mock_evaluator, mock_results_manager, mock_config
    ):
        """Test summary calculation when all tests pass."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            dataset_manager=mock_dataset_manager,
            evaluator=mock_evaluator,
            results_manager=mock_results_manager,
            config=mock_config,
        )

        # Create test results
        results = [
            TestResult(
                test_case_id="onb_001",
                run_id="run_001",
                timestamp=datetime.now(UTC),
                akr_response=AKRResponse(
                    answer="Answer",
                    route="doc",
                    confidence=0.95,
                    sources=[],
                    latency_ms=100,
                ),
                evaluator_results=[
                    EvaluatorResult(evaluator_name="test", passed=True, score=1.0, details={})
                ],
                judge_score=None,
                passed=True,
                overall_score=1.0,
                judge_input_tokens=0,
                judge_output_tokens=0,
                judge_cost_usd=0.0,
            ),
            TestResult(
                test_case_id="dbg_001",
                run_id="run_001",
                timestamp=datetime.now(UTC),
                akr_response=AKRResponse(
                    answer="Answer",
                    route="doc",
                    confidence=0.95,
                    sources=[],
                    latency_ms=100,
                ),
                evaluator_results=[
                    EvaluatorResult(evaluator_name="test", passed=True, score=1.0, details={})
                ],
                judge_score=None,
                passed=True,
                overall_score=1.0,
                judge_input_tokens=0,
                judge_output_tokens=0,
                judge_cost_usd=0.0,
            ),
        ]

        started_at = datetime.now(UTC)
        completed_at = datetime.now(UTC)

        summary = runner._calculate_summary(
            run_id="run_001",
            dataset_version="v1",
            config_name="default",
            mock_mode="good",
            started_at=started_at,
            completed_at=completed_at,
            results=results,
        )

        assert summary.run_id == "run_001"
        assert summary.dataset_version == "v1"
        assert summary.total_count == 2
        assert summary.passed_count == 2
        assert summary.failed_count == 0
        assert summary.error_count == 0
        assert summary.avg_overall_score == 1.0

    def test_calculate_summary_with_failures(
        self, mock_dataset_manager, mock_evaluator, mock_results_manager, mock_config
    ):
        """Test summary calculation with some failures."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            dataset_manager=mock_dataset_manager,
            evaluator=mock_evaluator,
            results_manager=mock_results_manager,
            config=mock_config,
        )

        # Create test results with one failure
        results = [
            TestResult(
                test_case_id="onb_001",
                run_id="run_001",
                timestamp=datetime.now(UTC),
                akr_response=AKRResponse(
                    answer="Answer",
                    route="doc",
                    confidence=0.95,
                    sources=[],
                    latency_ms=100,
                ),
                evaluator_results=[
                    EvaluatorResult(evaluator_name="test", passed=True, score=1.0, details={})
                ],
                judge_score=None,
                passed=True,
                overall_score=1.0,
                judge_input_tokens=0,
                judge_output_tokens=0,
                judge_cost_usd=0.0,
            ),
            TestResult(
                test_case_id="dbg_001",
                run_id="run_001",
                timestamp=datetime.now(UTC),
                akr_response=AKRResponse(
                    answer="Answer",
                    route="wrong",
                    confidence=0.5,
                    sources=[],
                    latency_ms=100,
                ),
                evaluator_results=[
                    EvaluatorResult(evaluator_name="test", passed=False, score=0.0, details={})
                ],
                judge_score=None,
                passed=False,
                overall_score=0.0,
                judge_input_tokens=0,
                judge_output_tokens=0,
                judge_cost_usd=0.0,
            ),
        ]

        started_at = datetime.now(UTC)
        completed_at = datetime.now(UTC)

        summary = runner._calculate_summary(
            run_id="run_001",
            dataset_version="v1",
            config_name="default",
            mock_mode="good",
            started_at=started_at,
            completed_at=completed_at,
            results=results,
        )

        assert summary.total_count == 2
        assert summary.passed_count == 1
        assert summary.failed_count == 1
        assert summary.error_count == 0
        assert summary.avg_overall_score == 0.5

    def test_calculate_summary_with_errors(
        self, mock_dataset_manager, mock_evaluator, mock_results_manager, mock_config
    ):
        """Test summary calculation with errors."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            dataset_manager=mock_dataset_manager,
            evaluator=mock_evaluator,
            results_manager=mock_results_manager,
            config=mock_config,
        )

        # Create test results with one error
        results = [
            TestResult(
                test_case_id="onb_001",
                run_id="run_001",
                timestamp=datetime.now(UTC),
                akr_response=AKRResponse(
                    answer="",
                    route="",
                    confidence=0.0,
                    sources=[],
                    latency_ms=0,
                ),
                evaluator_results=[
                    EvaluatorResult(
                        evaluator_name="error",
                        passed=False,
                        score=0.0,
                        details={"error": "AKR timeout"},
                    )
                ],
                judge_score=None,
                passed=False,
                overall_score=0.0,
                judge_input_tokens=0,
                judge_output_tokens=0,
                judge_cost_usd=0.0,
            ),
        ]

        started_at = datetime.now(UTC)
        completed_at = datetime.now(UTC)

        summary = runner._calculate_summary(
            run_id="run_001",
            dataset_version="v1",
            config_name="default",
            mock_mode="good",
            started_at=started_at,
            completed_at=completed_at,
            results=results,
        )

        assert summary.total_count == 1
        assert summary.passed_count == 0
        assert summary.failed_count == 0
        assert summary.error_count == 1


class TestRun:
    """Tests for full evaluation run."""

    @pytest.mark.asyncio
    async def test_run_success(
        self, mock_dataset_manager, mock_evaluator, mock_results_manager, mock_config
    ):
        """Test successful full evaluation run."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            dataset_manager=mock_dataset_manager,
            evaluator=mock_evaluator,
            results_manager=mock_results_manager,
            config=mock_config,
        )

        # Mock AKR query
        with patch.object(runner, "_query_akr") as mock_query:
            mock_query.return_value = AKRResponse(
                answer="Test answer",
                route="doc",
                confidence=0.95,
                sources=["source1"],
                latency_ms=100,
            )

            summary = await runner.run(
                dataset_version="v1",
                config_name="default",
                mock_mode="good",
            )

        from akr_evals.core.schemas import RunSummary

        assert isinstance(summary, RunSummary)
        assert summary.dataset_version == "v1"
        assert summary.config_name == "default"
        assert summary.mock_mode == "good"
        assert summary.total_count == 2  # From mock dataset
        assert mock_dataset_manager.load.called
        assert mock_results_manager.store_run.called
        assert mock_results_manager.store_results.called

    @pytest.mark.asyncio
    async def test_run_with_progress_callback(
        self, mock_dataset_manager, mock_evaluator, mock_results_manager, mock_config
    ):
        """Test evaluation run with progress callback."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            dataset_manager=mock_dataset_manager,
            evaluator=mock_evaluator,
            results_manager=mock_results_manager,
            config=mock_config,
        )

        progress_calls = []

        def progress_callback(completed: int, total: int):
            progress_calls.append((completed, total))

        # Mock AKR query
        with patch.object(runner, "_query_akr") as mock_query:
            mock_query.return_value = AKRResponse(
                answer="Test answer",
                route="doc",
                confidence=0.95,
                sources=["source1"],
                latency_ms=100,
            )

            await runner.run(
                dataset_version="v1",
                config_name="default",
                mock_mode="good",
                progress_callback=progress_callback,
            )

        # Should have been called twice (one for each test case)
        assert len(progress_calls) == 2
        assert progress_calls[-1] == (2, 2)  # Final call should be (2, 2)

    @pytest.mark.asyncio
    async def test_run_dataset_load_failure(
        self, mock_dataset_manager, mock_evaluator, mock_results_manager, mock_config
    ):
        """Test run when dataset loading fails."""
        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            dataset_manager=mock_dataset_manager,
            evaluator=mock_evaluator,
            results_manager=mock_results_manager,
            config=mock_config,
        )

        mock_dataset_manager.load.side_effect = Exception("Dataset not found")

        with pytest.raises(EvalRunnerError, match="Evaluation run failed"):
            await runner.run(
                dataset_version="v1",
                config_name="default",
                mock_mode="good",
            )

    @pytest.mark.asyncio
    async def test_run_parallel_execution(
        self, mock_dataset_manager, mock_evaluator, mock_results_manager, mock_config
    ):
        """Test that evaluations run in parallel with semaphore."""
        # Set low concurrency to verify semaphore works
        mock_config.evaluation.concurrency = 1

        runner = EvalRunner(
            akr_url="http://localhost:8080/query",
            dataset_manager=mock_dataset_manager,
            evaluator=mock_evaluator,
            results_manager=mock_results_manager,
            config=mock_config,
        )

        # Track evaluation order
        eval_order = []

        async def slow_query(query: str) -> AKRResponse:
            eval_order.append(query)
            await asyncio.sleep(0.01)  # Small delay to ensure sequential execution
            return AKRResponse(
                answer="Test answer",
                route="doc",
                confidence=0.95,
                sources=[],
                latency_ms=10,
            )

        with patch.object(runner, "_query_akr", side_effect=slow_query):
            await runner.run(
                dataset_version="v1",
                config_name="default",
                mock_mode="good",
            )

        # Should have evaluated both test cases
        assert len(eval_order) == 2
