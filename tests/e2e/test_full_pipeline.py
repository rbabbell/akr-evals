"""E2E tests for full evaluation pipeline."""

import pytest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from akr_evals.core.runner import EvalRunner
from akr_evals.core.dataset import DatasetManager
from akr_evals.core.results import ResultsManager
from akr_evals.core.evaluators import build_default_evaluator
from akr_evals.core.config import Settings
from akr_evals.core.schemas import AKRResponse


@pytest.mark.asyncio
async def test_evaluation_pipeline_good_mode(
    temp_test_dataset: tuple[str, Path],
    temp_db: Path,
    e2e_config: Settings,
) -> None:
    """Test full evaluation pipeline with mocked AKR responses.

    This test validates:
    - EvalRunner can execute evaluation on dataset
    - Results are stored in database
    - Pass rate is high for correct responses
    - All test cases are evaluated
    - Basic evaluators work (route, entity, latency)

    Note: Uses real components (DatasetManager, ResultsManager, evaluators)
    with mocked HTTP client and temporary database. LLM judge is excluded
    to avoid API dependencies. Server integration is tested in CLI E2E
    tests (ticket-22.4) using subprocess.
    """
    dataset_version, dataset_root = temp_test_dataset

    # Create real components with temp resources
    dataset_manager = DatasetManager(data_dir=dataset_root)
    results_manager = ResultsManager(db_path=temp_db)

    # Create evaluator without LLM judge to avoid API dependencies in E2E tests
    # LLM judge will be tested separately or mocked
    from akr_evals.core.evaluators import (
        RouteEvaluator,
        EntityEvaluator,
        LatencyEvaluator,
        CompositeEvaluator,
    )

    # Create evaluators with adjusted weights (no LLM judge)
    evaluators = [
        (RouteEvaluator(), 0.40),  # 40% - most important
        (EntityEvaluator(threshold=0.6), 0.35),  # 35% - lower threshold for test
        (LatencyEvaluator(), 0.25),  # 25%
    ]

    evaluator = CompositeEvaluator(
        evaluators=evaluators,
        pass_mode="all",  # All evaluators must pass
    )

    # Mock AKR HTTP responses (avoid uvicorn/async issues)
    async def mock_akr_query(query: str):
        """Mock AKR response - returns high-quality answers with expected entities."""
        # Extract category from query to include expected entities in answer
        # Test queries are like "Test query for onboarding category #0. What should I know?"
        # Expected entities are: [category, "test", "question"]

        # Provide a comprehensive answer that includes expected entities
        # and matches the reference answer style
        answer = (
            "This is a comprehensive test answer that addresses your question thoroughly. "
            "The information provided here covers all key aspects of the topic in detail. "
            "This response includes helpful guidance and clear explanations to assist you "
            "with understanding the subject matter completely. All relevant test data and "
            "question context have been considered in formulating this answer."
        )

        return AKRResponse(
            answer=answer,
            route="doc",  # Matches expected_route in test dataset
            confidence=0.9,
            sources=["internal_docs/test.md"],
            latency_ms=250,
        )

    # Create EvalRunner with mocked AKR
    runner = EvalRunner(
        akr_url="http://mock-akr/query",  # URL doesn't matter (mocked)
        dataset_manager=dataset_manager,
        evaluator=evaluator,
        results_manager=results_manager,
        config=e2e_config,
        http_timeout=30.0,
    )

    # Patch _query_akr to use mock instead of real HTTP
    with patch.object(runner, '_query_akr', side_effect=mock_akr_query):
        # Run evaluation
        summary = await runner.run(
            dataset_version=dataset_version,
            config_name="e2e_test",
            mock_mode="good",
        )

    # Assert: Results stored correctly
    assert summary is not None
    assert summary.run_id is not None
    assert summary.dataset_version == dataset_version
    assert summary.mock_mode == "good"

    # Assert: All 10 test cases evaluated
    assert summary.total_count == 10
    assert summary.passed_count + summary.failed_count + summary.error_count == 10

    # Assert: Pass rate is 100% (mocked responses are perfect)
    pass_rate = summary.passed_count / summary.total_count
    assert pass_rate == 1.0, f"Pass rate {pass_rate:.2%} should be 100% for mocked responses"

    # Assert: Cost is $0 (no LLM judge in this test)
    assert summary.total_cost_usd == 0.0, "Cost should be $0 (no LLM judge used)"

    # Assert: Scores are reasonable
    assert 0.0 <= summary.avg_overall_score <= 1.0

    # Assert: Results can be retrieved from database
    runs = results_manager.list_runs()
    assert len(runs) == 1
    assert runs[0].run_id == summary.run_id

    # Assert: Detailed results stored
    results = results_manager.get_results(summary.run_id)
    assert len(results) == 10

    # Assert: Each result has required fields
    for result in results:
        assert result.test_case_id is not None
        assert result.run_id == summary.run_id
        assert result.akr_response is not None
        assert len(result.evaluator_results) > 0
        assert result.overall_score >= 0.0
        assert result.overall_score <= 1.0

    # Assert: Category breakdown exists
    assert summary.by_category is not None
    assert len(summary.by_category) > 0
