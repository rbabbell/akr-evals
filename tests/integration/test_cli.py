"""Integration tests for CLI commands."""

import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from typer.testing import CliRunner

from akr_evals.cli.main import app
from akr_evals.core.schemas import (
    AKRResponse,
    CategoryStats,
    EvaluatorResult,
    RunComparison,
    RunSummary,
    TestResult,
)

runner = CliRunner()


@pytest.fixture
def sample_run_summary() -> RunSummary:
    """Create a sample RunSummary for testing."""
    return RunSummary(
        run_id="run_20241204_120000_abc123",
        dataset_version="v1",
        config_name="default",
        mock_mode="good",
        started_at=datetime(2024, 12, 4, 12, 0, 0, tzinfo=UTC),
        completed_at=datetime(2024, 12, 4, 12, 5, 0, tzinfo=UTC),
        total_count=100,
        passed_count=85,
        failed_count=15,
        error_count=0,
        avg_accuracy=4.2,
        avg_completeness=4.0,
        avg_helpfulness=4.1,
        avg_overall_score=0.85,
        by_category={
            "onboarding": CategoryStats(total=20, passed=18, failed=2, avg_score=0.90),
            "debugging": CategoryStats(total=20, passed=17, failed=3, avg_score=0.85),
            "architecture": CategoryStats(total=20, passed=16, failed=4, avg_score=0.80),
            "incidents": CategoryStats(total=20, passed=17, failed=3, avg_score=0.85),
            "policy": CategoryStats(total=20, passed=17, failed=3, avg_score=0.85),
        },
        total_cost_usd=0.5432,
    )


@pytest.fixture
def sample_comparison() -> RunComparison:
    """Create a sample RunComparison for testing."""
    return RunComparison(
        baseline_run_id="run_baseline",
        comparison_run_id="run_comparison",
        pass_rate_delta=-5.0,
        avg_score_delta=-0.05,
        is_significant=True,
        p_value=0.023,
        category_deltas={
            "onboarding": 0.02,
            "debugging": -0.08,
            "architecture": -0.12,
            "incidents": 0.01,
            "policy": 0.00,
        },
        passed_to_failed=["dbg_003", "dbg_007", "arc_012"],
        failed_to_passed=["onb_004"],
    )


@pytest.fixture
def sample_test_result() -> TestResult:
    """Create a sample TestResult for testing."""
    return TestResult(
        test_case_id="onb_001",
        run_id="run_20241204_120000_abc123",
        timestamp=datetime(2024, 12, 4, 12, 1, 0, tzinfo=UTC),
        akr_response=AKRResponse(
            answer="Setup dev environment by following docs",
            route="doc",
            confidence=0.95,
            sources=["internal_docs"],
            latency_ms=342,
        ),
        evaluator_results=[
            EvaluatorResult(
                evaluator_name="composite",
                passed=True,
                score=0.90,
                details={},
            )
        ],
        judge_score=None,
        passed=True,
        overall_score=0.90,
        judge_input_tokens=0,
        judge_output_tokens=0,
        judge_cost_usd=0.0,
    )


class TestListCommand:
    """Test the 'list' command."""

    @patch("akr_evals.cli.main.ResultsManager")
    def test_list_runs_success(self, mock_results_manager, sample_run_summary):
        """Test listing runs successfully."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.list_runs.return_value = [sample_run_summary]
        mock_results_manager.return_value = mock_manager

        # Run command
        result = runner.invoke(app, ["list"])

        # Assert
        assert result.exit_code == 0
        assert "run_20241204_120000_abc123" in result.stdout
        assert "v1" in result.stdout
        # Pass rate might be formatted with color codes, so just check for "85"
        assert "85" in result.stdout

    @patch("akr_evals.cli.main.ResultsManager")
    def test_list_runs_empty(self, mock_results_manager):
        """Test listing runs when no runs exist."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.list_runs.return_value = []
        mock_results_manager.return_value = mock_manager

        # Run command
        result = runner.invoke(app, ["list"])

        # Assert
        assert result.exit_code == 0
        assert "No evaluation runs found" in result.stdout

    @patch("akr_evals.cli.main.ResultsManager")
    def test_list_runs_with_dataset_filter(self, mock_results_manager, sample_run_summary):
        """Test listing runs filtered by dataset."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.list_runs.return_value = [sample_run_summary]
        mock_results_manager.return_value = mock_manager

        # Run command
        result = runner.invoke(app, ["list", "--dataset", "v1"])

        # Assert
        assert result.exit_code == 0
        assert "run_20241204_120000_abc123" in result.stdout

    @patch("akr_evals.cli.main.ResultsManager")
    def test_list_runs_with_limit(self, mock_results_manager, sample_run_summary):
        """Test listing runs with limit."""
        # Setup mock - create multiple runs
        runs = [sample_run_summary] * 30
        mock_manager = MagicMock()
        mock_manager.list_runs.return_value = runs
        mock_results_manager.return_value = mock_manager

        # Run command with limit
        result = runner.invoke(app, ["list", "--limit", "10"])

        # Assert
        assert result.exit_code == 0
        assert "showing 10 of 30" in result.stdout


class TestShowCommand:
    """Test the 'show' command."""

    @patch("akr_evals.cli.main.ResultsManager")
    def test_show_run_success(self, mock_results_manager, sample_run_summary):
        """Test showing a run successfully."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_run.return_value = sample_run_summary
        mock_results_manager.return_value = mock_manager

        # Run command
        result = runner.invoke(app, ["show", "run_20241204_120000_abc123"])

        # Assert
        assert result.exit_code == 0
        assert "run_20241204_120000_abc123" in result.stdout
        assert "Overall Results" in result.stdout
        assert "Results by Category" in result.stdout

    @patch("akr_evals.cli.main.ResultsManager")
    def test_show_run_not_found(self, mock_results_manager):
        """Test showing a run that doesn't exist."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_run.return_value = None
        mock_results_manager.return_value = mock_manager

        # Run command
        result = runner.invoke(app, ["show", "nonexistent_run"])

        # Assert
        assert result.exit_code == 2
        assert "Run not found" in result.stdout


class TestCompareCommand:
    """Test the 'compare' command."""

    @patch("akr_evals.cli.main.ComparisonEngine")
    def test_compare_success(self, mock_engine, sample_comparison):
        """Test comparing runs successfully."""
        # Setup mock
        mock_instance = MagicMock()
        mock_instance.compare.return_value = sample_comparison
        mock_engine.return_value = mock_instance

        # Run command
        result = runner.invoke(app, ["compare", "run_baseline", "run_comparison"])

        # Assert
        assert result.exit_code == 0
        assert "Run Comparison" in result.stdout
        assert "Overall Changes" in result.stdout
        assert "Changes by Category" in result.stdout
        assert "Flipped Test Cases" in result.stdout
        assert "REGRESSION DETECTED" in result.stdout

    @patch("akr_evals.cli.main.ComparisonEngine")
    def test_compare_fail_on_regression(self, mock_engine, sample_comparison):
        """Test compare with fail-on-regression flag."""
        # Setup mock
        mock_instance = MagicMock()
        mock_instance.compare.return_value = sample_comparison
        mock_engine.return_value = mock_instance

        # Run command with --fail-on-regression
        result = runner.invoke(
            app, ["compare", "run_baseline", "run_comparison", "--fail-on-regression"]
        )

        # Assert
        assert result.exit_code == 1  # Should fail due to regression
        assert "Regression detected" in result.stdout

    @patch("akr_evals.cli.main.ComparisonEngine")
    def test_compare_no_regression(self, mock_engine):
        """Test compare with no regression."""
        # Setup mock - create non-regressed comparison
        no_regression = RunComparison(
            baseline_run_id="run_baseline",
            comparison_run_id="run_comparison",
            pass_rate_delta=0.0,
            avg_score_delta=0.01,
            is_significant=False,
            p_value=0.52,
            category_deltas={},
            passed_to_failed=[],
            failed_to_passed=[],
        )
        mock_instance = MagicMock()
        mock_instance.compare.return_value = no_regression
        mock_engine.return_value = mock_instance

        # Run command
        result = runner.invoke(app, ["compare", "run_baseline", "run_comparison"])

        # Assert
        assert result.exit_code == 0
        assert "No significant change detected" in result.stdout

    @patch("akr_evals.cli.main.ComparisonEngine")
    def test_compare_show_flipped_limit(self, mock_engine, sample_comparison):
        """Test compare with custom flipped cases limit."""
        # Setup mock
        mock_instance = MagicMock()
        mock_instance.compare.return_value = sample_comparison
        mock_engine.return_value = mock_instance

        # Run command with custom limit
        result = runner.invoke(
            app, ["compare", "run_baseline", "run_comparison", "--show-flipped", "5"]
        )

        # Assert
        assert result.exit_code == 0
        assert "Flipped Test Cases" in result.stdout


class TestReportCommand:
    """Test the 'report' command."""

    @patch("akr_evals.cli.main.ResultsManager")
    def test_report_table_format(
        self, mock_results_manager, sample_run_summary, sample_test_result
    ):
        """Test report with table format (default)."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_run.return_value = sample_run_summary
        mock_manager.get_results.return_value = [sample_test_result]
        mock_results_manager.return_value = mock_manager

        # Run command
        result = runner.invoke(app, ["report", "run_20241204_120000_abc123"])

        # Assert
        assert result.exit_code == 0
        assert "Evaluation Run Summary" in result.stdout
        assert "Detailed Results" in result.stdout
        assert "onb_001" in result.stdout

    @patch("akr_evals.cli.main.ResultsManager")
    def test_report_json_format(self, mock_results_manager, sample_run_summary, sample_test_result):
        """Test report with JSON format."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_run.return_value = sample_run_summary
        mock_manager.get_results.return_value = [sample_test_result]
        mock_results_manager.return_value = mock_manager

        # Run command
        result = runner.invoke(
            app, ["report", "run_20241204_120000_abc123", "--format", "json"]
        )

        # Assert
        assert result.exit_code == 0
        data = json.loads(result.stdout)
        assert data["run_id"] == "run_20241204_120000_abc123"
        assert data["total_count"] == 100
        assert len(data["results"]) == 1

    @patch("akr_evals.cli.main.ResultsManager")
    def test_report_csv_format(self, mock_results_manager, sample_run_summary, sample_test_result):
        """Test report with CSV format."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_run.return_value = sample_run_summary
        mock_manager.get_results.return_value = [sample_test_result]
        mock_results_manager.return_value = mock_manager

        # Run command
        result = runner.invoke(
            app, ["report", "run_20241204_120000_abc123", "--format", "csv"]
        )

        # Assert
        assert result.exit_code == 0
        lines = result.stdout.strip().split("\n")
        assert "test_case_id" in lines[0]  # Header
        assert "onb_001" in lines[1]  # Data

    @patch("akr_evals.cli.main.ResultsManager")
    def test_report_to_file(self, mock_results_manager, sample_run_summary, sample_test_result):
        """Test report with output to file."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_run.return_value = sample_run_summary
        mock_manager.get_results.return_value = [sample_test_result]
        mock_results_manager.return_value = mock_manager

        with tempfile.TemporaryDirectory() as tmpdir:
            output_file = Path(tmpdir) / "report.json"

            # Run command
            result = runner.invoke(
                app,
                [
                    "report",
                    "run_20241204_120000_abc123",
                    "--format",
                    "json",
                    "--output",
                    str(output_file),
                ],
            )

            # Assert
            assert result.exit_code == 0
            assert output_file.exists()
            assert "Report saved" in result.stdout

            # Verify file contents
            data = json.loads(output_file.read_text())
            assert data["run_id"] == "run_20241204_120000_abc123"

    @patch("akr_evals.cli.main.ResultsManager")
    def test_report_with_category_filter(
        self, mock_results_manager, sample_run_summary, sample_test_result
    ):
        """Test report with category filter."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_run.return_value = sample_run_summary
        mock_manager.get_results.return_value = [sample_test_result]
        mock_results_manager.return_value = mock_manager

        # Run command
        result = runner.invoke(
            app, ["report", "run_20241204_120000_abc123", "--category", "onboarding"]
        )

        # Assert
        assert result.exit_code == 0
        # Verify that get_results was called with category filter
        mock_manager.get_results.assert_called_once()
        call_kwargs = mock_manager.get_results.call_args.kwargs
        assert call_kwargs["category"] == "onboarding"

    @patch("akr_evals.cli.main.ResultsManager")
    def test_report_with_passed_filter(
        self, mock_results_manager, sample_run_summary, sample_test_result
    ):
        """Test report with passed/failed filter."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_run.return_value = sample_run_summary
        mock_manager.get_results.return_value = [sample_test_result]
        mock_results_manager.return_value = mock_manager

        # Run command
        result = runner.invoke(
            app, ["report", "run_20241204_120000_abc123", "--passed"]
        )

        # Assert
        assert result.exit_code == 0
        # Verify that get_results was called with passed filter
        mock_manager.get_results.assert_called_once()
        call_kwargs = mock_manager.get_results.call_args.kwargs
        assert call_kwargs["passed"] is True

    @patch("akr_evals.cli.main.ResultsManager")
    def test_report_invalid_format(self, mock_results_manager, sample_run_summary):
        """Test report with invalid format."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_run.return_value = sample_run_summary
        mock_results_manager.return_value = mock_manager

        # Run command
        result = runner.invoke(
            app, ["report", "run_20241204_120000_abc123", "--format", "invalid"]
        )

        # Assert
        assert result.exit_code == 2
        assert "Unknown format" in result.stdout


class TestRunCommand:
    """Test the 'run' command."""

    @patch("akr_evals.cli.main.EvalRunner")
    @patch("akr_evals.cli.main.DatasetManager")
    @patch("akr_evals.cli.main.load_config")
    def test_run_success(
        self, mock_load_config, mock_dataset_manager, mock_eval_runner, sample_run_summary
    ):
        """Test running evaluation successfully."""
        # Setup mocks
        mock_config = MagicMock()
        mock_config.evaluation.concurrency = 10
        mock_config.evaluation.judge_model = "gpt-4o"
        mock_load_config.return_value = mock_config

        mock_dataset = MagicMock()
        mock_dataset.test_cases = [MagicMock()] * 10  # 10 test cases
        mock_dm = MagicMock()
        mock_dm.load.return_value = mock_dataset
        mock_dataset_manager.return_value = mock_dm

        # Mock runner.run to return summary
        async def mock_run(*args, **kwargs):
            # Call progress callback if provided
            if "progress_callback" in kwargs and kwargs["progress_callback"]:
                for i in range(1, 11):
                    kwargs["progress_callback"](i, 10)
            return sample_run_summary

        mock_runner = MagicMock()
        mock_runner.run = AsyncMock(side_effect=mock_run)
        mock_eval_runner.return_value = mock_runner

        # Run command
        result = runner.invoke(app, ["run", "v1"])

        # Assert
        assert result.exit_code == 0
        assert "Evaluation Complete" in result.stdout
        assert "run_20241204_120000_abc123" in result.stdout

    @patch("akr_evals.cli.main.EvalRunner")
    @patch("akr_evals.cli.main.DatasetManager")
    @patch("akr_evals.cli.main.load_config")
    def test_run_with_fail_on_regression(
        self, mock_load_config, mock_dataset_manager, mock_eval_runner, sample_run_summary
    ):
        """Test run with fail-on-regression flag."""
        # Setup mocks (same as above)
        mock_config = MagicMock()
        mock_config.evaluation.concurrency = 10
        mock_config.evaluation.judge_model = "gpt-4o"
        mock_load_config.return_value = mock_config

        mock_dataset = MagicMock()
        mock_dataset.test_cases = [MagicMock()] * 10
        mock_dm = MagicMock()
        mock_dm.load.return_value = mock_dataset
        mock_dataset_manager.return_value = mock_dm

        # Create summary with low pass rate
        low_pass_summary = RunSummary(
            run_id="run_low_pass",
            dataset_version="v1",
            config_name="default",
            mock_mode="good",
            started_at=datetime(2024, 12, 4, 12, 0, 0, tzinfo=UTC),
            completed_at=datetime(2024, 12, 4, 12, 5, 0, tzinfo=UTC),
            total_count=100,
            passed_count=75,  # 75% pass rate (below 90%)
            failed_count=25,
            error_count=0,
            avg_accuracy=3.5,
            avg_completeness=3.5,
            avg_helpfulness=3.5,
            avg_overall_score=0.75,
            by_category={},
            total_cost_usd=0.5,
        )

        mock_runner = MagicMock()
        mock_runner.run = AsyncMock(return_value=low_pass_summary)
        mock_eval_runner.return_value = mock_runner

        # Run command with --fail-on-regression
        result = runner.invoke(app, ["run", "v1", "--fail-on-regression"])

        # Assert
        assert result.exit_code == 1  # Should fail
        assert "below 90% threshold" in result.stdout

    @patch("akr_evals.cli.main.DatasetManager")
    @patch("akr_evals.cli.main.load_config")
    def test_run_dataset_not_found(self, mock_load_config, mock_dataset_manager):
        """Test run with dataset that doesn't exist."""
        # Setup mocks
        mock_config = MagicMock()
        mock_load_config.return_value = mock_config

        from akr_evals.core.dataset import DatasetNotFoundError

        mock_dm = MagicMock()
        mock_dm.load.side_effect = DatasetNotFoundError("Dataset not found: v999")
        mock_dataset_manager.return_value = mock_dm

        # Run command
        result = runner.invoke(app, ["run", "v999"])

        # Assert
        assert result.exit_code == 2
        assert "Dataset not found" in result.stdout


class TestExitCodes:
    """Test CLI exit codes for CI/CD integration."""

    @patch("akr_evals.cli.main.ResultsManager")
    def test_exit_code_0_on_success(self, mock_results_manager, sample_run_summary):
        """Test exit code 0 on successful operations."""
        mock_manager = MagicMock()
        mock_manager.list_runs.return_value = [sample_run_summary]
        mock_results_manager.return_value = mock_manager

        result = runner.invoke(app, ["list"])
        assert result.exit_code == 0

    @patch("akr_evals.cli.main.ComparisonEngine")
    def test_exit_code_1_on_regression(self, mock_engine, sample_comparison):
        """Test exit code 1 when regression is detected with --fail-on-regression."""
        mock_instance = MagicMock()
        mock_instance.compare.return_value = sample_comparison
        mock_engine.return_value = mock_instance

        result = runner.invoke(
            app, ["compare", "run_baseline", "run_comparison", "--fail-on-regression"]
        )
        assert result.exit_code == 1

    @patch("akr_evals.cli.main.ResultsManager")
    def test_exit_code_2_on_error(self, mock_results_manager):
        """Test exit code 2 on operational errors."""
        mock_manager = MagicMock()
        mock_manager.get_run.return_value = None
        mock_results_manager.return_value = mock_manager

        result = runner.invoke(app, ["show", "nonexistent_run"])
        assert result.exit_code == 2
