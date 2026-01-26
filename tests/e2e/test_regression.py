"""E2E tests for regression detection across quality modes."""

import pytest
from pathlib import Path
from unittest.mock import patch

from akr_evals.core.runner import EvalRunner
from akr_evals.core.dataset import DatasetManager
from akr_evals.core.results import ResultsManager
from akr_evals.core.config import Settings
from akr_evals.core.schemas import AKRResponse
from akr_evals.core.evaluators import (
    RouteEvaluator,
    EntityEvaluator,
    LatencyEvaluator,
    CompositeEvaluator,
)


@pytest.mark.asyncio
async def test_regression_detection_good_vs_degraded(
    temp_test_dataset: tuple[str, Path],
    temp_db: Path,
    e2e_config: Settings,
) -> None:
    """Test regression detection by comparing GOOD vs DEGRADED mode results.

    This test validates:
    - Evaluation can run in both quality modes
    - DEGRADED mode has lower pass rate than GOOD mode
    - DEGRADED mode has lower avg score than GOOD mode
    - Results are properly differentiated and stored
    - Regression detection logic works

    Note: Uses mocked AKR responses to simulate quality degradation.
    """
    dataset_version, dataset_root = temp_test_dataset

    # Create real components with temp resources
    dataset_manager = DatasetManager(data_dir=dataset_root)
    results_manager = ResultsManager(db_path=temp_db)

    # Create evaluator without LLM judge (for speed and reliability)
    evaluators = [
        (RouteEvaluator(), 0.40),
        (EntityEvaluator(threshold=0.6), 0.35),
        (LatencyEvaluator(), 0.25),
    ]

    evaluator = CompositeEvaluator(
        evaluators=evaluators,
        pass_mode="all",
    )

    # Mock AKR responses for GOOD mode
    async def mock_akr_query_good(query: str):
        """Mock high-quality AKR responses."""
        return AKRResponse(
            answer=(
                "This is a comprehensive test answer that addresses your question thoroughly. "
                "The information provided here covers all key aspects of the topic in detail. "
                "This response includes helpful guidance and clear explanations to assist you "
                "with understanding the subject matter completely. All relevant test data and "
                "question context have been considered in formulating this answer."
            ),
            route="doc",
            confidence=0.9,
            sources=["internal_docs/test.md"],
            latency_ms=250,
        )

    # Mock AKR responses for DEGRADED mode
    async def mock_akr_query_degraded(query: str):
        """Mock degraded AKR responses (wrong route, incomplete answers, slow)."""
        return AKRResponse(
            answer="Brief incomplete answer.",  # Missing entities, too short
            route="fallback",  # Wrong route (expected: "doc")
            confidence=0.5,
            sources=[],
            latency_ms=1800,  # Slower response
        )

    # Create EvalRunner
    runner = EvalRunner(
        akr_url="http://mock-akr/query",
        dataset_manager=dataset_manager,
        evaluator=evaluator,
        results_manager=results_manager,
        config=e2e_config,
        http_timeout=30.0,
    )

    # Run evaluation in GOOD mode
    with patch.object(runner, "_query_akr", side_effect=mock_akr_query_good):
        summary_good = await runner.run(
            dataset_version=dataset_version,
            config_name="e2e_test",
            mock_mode="good",
        )

    # Run evaluation in DEGRADED mode
    with patch.object(runner, "_query_akr", side_effect=mock_akr_query_degraded):
        summary_degraded = await runner.run(
            dataset_version=dataset_version,
            config_name="e2e_test",
            mock_mode="degraded",
        )

    # Assert: Both runs completed successfully
    assert summary_good is not None
    assert summary_degraded is not None
    assert summary_good.total_count == 10
    assert summary_degraded.total_count == 10

    # Assert: GOOD mode has higher pass rate
    pass_rate_good = summary_good.passed_count / summary_good.total_count
    pass_rate_degraded = summary_degraded.passed_count / summary_degraded.total_count

    assert pass_rate_good == 1.0, f"GOOD mode should have 100% pass rate, got {pass_rate_good:.2%}"
    assert (
        pass_rate_degraded < pass_rate_good
    ), f"DEGRADED mode ({pass_rate_degraded:.2%}) should have lower pass rate than GOOD mode ({pass_rate_good:.2%})"

    # Assert: GOOD mode has higher average score
    assert (
        summary_good.avg_overall_score > summary_degraded.avg_overall_score
    ), f"GOOD mode score ({summary_good.avg_overall_score:.3f}) should be higher than DEGRADED mode ({summary_degraded.avg_overall_score:.3f})"

    # Assert: DEGRADED mode has failures
    assert (
        summary_degraded.failed_count > 0
    ), "DEGRADED mode should have at least some failures"

    # Assert: Results stored separately with correct mock_mode
    runs = results_manager.list_runs()
    assert len(runs) == 2, "Should have 2 runs stored (good + degraded)"

    run_modes = {run.mock_mode for run in runs}
    assert "good" in run_modes, "Should have a run with mock_mode='good'"
    assert "degraded" in run_modes, "Should have a run with mock_mode='degraded'"

    # Assert: Can retrieve results for each run
    results_good = results_manager.get_results(summary_good.run_id)
    results_degraded = results_manager.get_results(summary_degraded.run_id)

    assert len(results_good) == 10
    assert len(results_degraded) == 10

    # Assert: Detailed comparison shows quality difference
    # Check first test case from each run
    result_good_0 = results_good[0]
    result_degraded_0 = results_degraded[0]

    assert result_good_0.passed is True, "First GOOD result should pass"
    assert result_degraded_0.passed is False, "First DEGRADED result should fail"
    assert (
        result_good_0.overall_score > result_degraded_0.overall_score
    ), "GOOD result score should be higher than DEGRADED result score"
