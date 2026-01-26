"""E2E tests for dashboard data integration."""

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
async def test_dashboard_data_integration(
    temp_test_dataset: tuple[str, Path],
    temp_db: Path,
    e2e_config: Settings,
) -> None:
    """Test that dashboard can load and process evaluation data.

    This test validates:
    - Dashboard can connect to results database
    - Dashboard can load run summaries
    - Dashboard can load detailed results
    - Dashboard data structures are complete
    - Dashboard handles empty database gracefully

    Note: This is a lightweight integration test that verifies data
    loading without actually rendering the Streamlit UI.
    """
    dataset_version, dataset_root = temp_test_dataset

    # Create components
    dataset_manager = DatasetManager(data_dir=dataset_root)
    results_manager = ResultsManager(db_path=temp_db)

    # Test 1: Dashboard can handle empty database
    runs = results_manager.list_runs()
    assert runs is not None, "Dashboard should handle empty database"
    assert isinstance(runs, list), "list_runs() should return a list"
    assert len(runs) == 0, "Empty database should have no runs"

    # Test 2: Create some evaluation data
    evaluators = [
        (RouteEvaluator(), 0.40),
        (EntityEvaluator(threshold=0.6), 0.35),
        (LatencyEvaluator(), 0.25),
    ]

    evaluator = CompositeEvaluator(evaluators=evaluators, pass_mode="all")

    async def mock_akr_query(query: str):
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

    runner = EvalRunner(
        akr_url="http://mock-akr/query",
        dataset_manager=dataset_manager,
        evaluator=evaluator,
        results_manager=results_manager,
        config=e2e_config,
        http_timeout=30.0,
    )

    # Run two evaluations (for comparison view testing)
    with patch.object(runner, "_query_akr", side_effect=mock_akr_query):
        summary1 = await runner.run(
            dataset_version=dataset_version,
            config_name="dashboard_test_1",
            mock_mode="good",
        )

        summary2 = await runner.run(
            dataset_version=dataset_version,
            config_name="dashboard_test_2",
            mock_mode="good",
        )

    # Test 3: Dashboard can load run summaries
    runs = results_manager.list_runs()
    assert len(runs) == 2, "Should have 2 evaluation runs"

    # Verify run summary data completeness
    for run in runs:
        assert run.run_id is not None, "Run should have ID"
        assert run.dataset_version == dataset_version, "Run should reference dataset"
        assert run.total_count == 10, "Run should have 10 test cases"
        assert run.passed_count >= 0, "Run should have pass count"
        assert run.failed_count >= 0, "Run should have fail count"
        assert run.avg_overall_score >= 0.0, "Run should have avg score"
        assert run.started_at is not None, "Run should have timestamp"

    # Test 4: Dashboard can load detailed results
    results1 = results_manager.get_results(summary1.run_id)
    results2 = results_manager.get_results(summary2.run_id)

    assert len(results1) == 10, "Should have 10 detailed results"
    assert len(results2) == 10, "Should have 10 detailed results"

    # Verify detailed result data completeness
    for result in results1:
        assert result.test_case_id is not None, "Result should have test case ID"
        assert result.run_id == summary1.run_id, "Result should reference run"
        assert result.akr_response is not None, "Result should have AKR response"
        assert len(result.evaluator_results) > 0, "Result should have evaluator results"
        assert 0.0 <= result.overall_score <= 1.0, "Result should have valid score"

    # Test 5: Dashboard can filter and aggregate data
    # Simulate what overview page does: aggregate by category
    category_counts = {}
    for result in results1:
        # Get test case to find category
        dataset = dataset_manager.load(dataset_version)
        test_case = next(
            (tc for tc in dataset.test_cases if tc.id == result.test_case_id), None
        )
        if test_case:
            category = test_case.category.value
            if category not in category_counts:
                category_counts[category] = {"passed": 0, "failed": 0, "total": 0}

            category_counts[category]["total"] += 1
            if result.passed:
                category_counts[category]["passed"] += 1
            else:
                category_counts[category]["failed"] += 1

    assert len(category_counts) == 5, "Should have 5 categories"
    for category, counts in category_counts.items():
        assert counts["total"] == 2, f"Category {category} should have 2 test cases"
        assert (
            counts["passed"] + counts["failed"] == counts["total"]
        ), f"Category {category} pass+fail should equal total"

    # Test 6: Dashboard can compare runs (comparison page)
    # Verify we have enough data to compare
    assert summary1.run_id != summary2.run_id, "Runs should have different IDs"
    assert (
        summary1.total_count == summary2.total_count
    ), "Runs should evaluate same dataset"

    # Can calculate deltas
    score_delta = summary1.avg_overall_score - summary2.avg_overall_score
    assert isinstance(score_delta, float), "Should be able to calculate score delta"

    # Test 7: Dashboard can analyze costs (cost page)
    total_cost = summary1.total_cost_usd + summary2.total_cost_usd
    assert total_cost == 0.0, "Mock evaluations should have $0 cost (no LLM judge)"

    # Test passes if all assertions above pass
    assert True, "Dashboard data integration works successfully"
