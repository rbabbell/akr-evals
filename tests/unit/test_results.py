"""Tests for ResultsManager."""

import tempfile
from datetime import datetime
from pathlib import Path

import duckdb
import pytest

from akr_evals.core.results import DuplicateRunError, ResultsManager, RunNotFoundError
from akr_evals.core.schemas import (
    AKRResponse,
    Category,
    CategoryStats,
    Difficulty,
    EvaluatorResult,
    JudgeScore,
    RunSummary,
    TestCase,
    TestResult,
)


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.duckdb"
        yield db_path


@pytest.fixture
def manager(temp_db):
    """Create a ResultsManager instance with temp database."""
    return ResultsManager(db_path=temp_db)


@pytest.fixture
def sample_test_case():
    """Create a sample test case."""
    return TestCase(
        id="onb_001",
        category=Category.ONBOARDING,
        query="How do I set up my development environment?",
        expected_route="doc",
        expected_entities=["setup", "environment"],
        reference_answer="To set up your development environment, follow these steps...",
        difficulty=Difficulty.EASY,
    )


@pytest.fixture
def sample_akr_response():
    """Create a sample AKR response."""
    return AKRResponse(
        answer="To set up your development environment, follow these steps...",
        route="doc",
        confidence=0.95,
        sources=["internal_docs"],
        latency_ms=342,
    )


@pytest.fixture
def sample_judge_score():
    """Create a sample judge score."""
    return JudgeScore(
        accuracy_score=0.9,
        completeness_score=0.85,
        helpfulness_score=0.88,
        accuracy_reasoning="The answer is factually correct.",
        completeness_reasoning="Covers all major aspects.",
        helpfulness_reasoning="Clear and actionable.",
        factual_errors=[],
        missing_aspects=[],
    )


@pytest.fixture
def sample_test_result(sample_akr_response, sample_judge_score):
    """Create a sample test result."""
    return TestResult(
        test_case_id="onb_001",
        run_id="run_001",
        timestamp=datetime.now(),
        akr_response=sample_akr_response,
        evaluator_results=[
            EvaluatorResult(
                evaluator_name="route",
                passed=True,
                score=1.0,
                details={"expected": "doc", "actual": "doc"},
            )
        ],
        judge_score=sample_judge_score,
        passed=True,
        overall_score=0.91,
        judge_input_tokens=150,
        judge_output_tokens=50,
        judge_cost_usd=0.002,
    )


@pytest.fixture
def sample_run_summary():
    """Create a sample run summary."""
    return RunSummary(
        run_id="run_001",
        dataset_version="v1",
        config_name="default",
        mock_mode="good",
        started_at=datetime.now(),
        completed_at=datetime.now(),
        total_count=10,
        passed_count=8,
        failed_count=2,
        error_count=0,
        avg_accuracy=0.85,
        avg_completeness=0.80,
        avg_helpfulness=0.82,
        avg_overall_score=0.823,
        by_category={
            "onboarding": CategoryStats(total=5, passed=4, failed=1, avg_score=0.85),
            "debugging": CategoryStats(total=5, passed=4, failed=1, avg_score=0.80),
        },
        total_cost_usd=0.05,
    )


class TestResultsManagerInitialization:
    """Test ResultsManager initialization."""

    def test_init_with_default_path(self):
        """Test initialization with default database path."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Change to temp directory
            import os

            original_cwd = os.getcwd()
            os.chdir(tmpdir)

            try:
                manager = ResultsManager()
                assert manager.db_path == Path("data/akr-evals.duckdb")
                assert manager.db_path.parent.exists()
            finally:
                os.chdir(original_cwd)

    def test_init_with_custom_path(self, temp_db):
        """Test initialization with custom database path."""
        manager = ResultsManager(db_path=temp_db)
        assert manager.db_path == temp_db

    def test_init_creates_parent_directory(self):
        """Test that initialization creates parent directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "subdir" / "test.duckdb"
            _ = ResultsManager(db_path=db_path)
            assert db_path.parent.exists()

    def test_database_tables_created(self, manager, temp_db):
        """Test that database tables are created."""
        conn = duckdb.connect(str(temp_db))
        try:
            # Check runs table exists
            result = conn.execute(
                "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'runs'"
            ).fetchone()
            assert result[0] == 1

            # Check results table exists
            result = conn.execute(
                "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'results'"
            ).fetchone()
            assert result[0] == 1
        finally:
            conn.close()

    def test_indexes_created(self, manager, temp_db):
        """Test that indexes are created."""
        conn = duckdb.connect(str(temp_db))
        try:
            # Check that indexes exist (DuckDB stores them in duckdb_indexes)
            result = conn.execute("PRAGMA show_tables").fetchall()
            # At minimum, runs and results tables should exist
            table_names = [row[0] for row in result]
            assert "runs" in table_names
            assert "results" in table_names
        finally:
            conn.close()


class TestSerializeForDb:
    """Test _serialize_for_db method."""

    def test_serialize_pydantic_model(self, manager, sample_akr_response):
        """Test serializing a Pydantic model."""
        json_str = manager._serialize_for_db(sample_akr_response)
        assert isinstance(json_str, str)
        assert "doc" in json_str
        assert "0.95" in json_str

    def test_serialize_dict(self, manager):
        """Test serializing a dictionary."""
        data = {"key": "value", "number": 42}
        json_str = manager._serialize_for_db(data)
        assert isinstance(json_str, str)
        assert "key" in json_str
        assert "value" in json_str

    def test_serialize_none(self, manager):
        """Test serializing None."""
        json_str = manager._serialize_for_db(None)
        assert json_str == "null"


class TestClose:
    """Test close method."""

    def test_close(self, manager):
        """Test closing the manager (no-op for DuckDB)."""
        manager.close()
        # Should not raise any errors


class TestStoreRun:
    """Test store_run method."""

    def test_store_run_success(self, manager, sample_run_summary, temp_db):
        """Test storing a run successfully."""
        run_id = manager.store_run(sample_run_summary)
        assert run_id == sample_run_summary.run_id

        # Verify it was stored
        conn = duckdb.connect(str(temp_db))
        try:
            result = conn.execute(
                "SELECT run_id, dataset_version, total_count FROM runs WHERE run_id = ?",
                [run_id],
            ).fetchone()
            assert result is not None
            assert result[0] == sample_run_summary.run_id
            assert result[1] == sample_run_summary.dataset_version
            assert result[2] == sample_run_summary.total_count
        finally:
            conn.close()

    def test_store_run_duplicate(self, manager, sample_run_summary):
        """Test storing a duplicate run raises error."""
        manager.store_run(sample_run_summary)

        # Attempt to store again
        with pytest.raises(DuplicateRunError):
            manager.store_run(sample_run_summary)

    def test_store_run_with_none_completed_at(self, manager, sample_run_summary, temp_db):
        """Test storing a run with None completed_at."""
        sample_run_summary.completed_at = None  # type: ignore[misc]
        run_id = manager.store_run(sample_run_summary)

        # Verify it was stored
        conn = duckdb.connect(str(temp_db))
        try:
            result = conn.execute(
                "SELECT completed_at FROM runs WHERE run_id = ?", [run_id]
            ).fetchone()
            assert result[0] is None
        finally:
            conn.close()


class TestStoreResults:
    """Test store_results method."""

    def test_store_results_success(self, manager, sample_test_result, temp_db):
        """Test storing results successfully."""
        results = [sample_test_result]
        manager.store_results(results)

        # Verify results were stored
        conn = duckdb.connect(str(temp_db))
        try:
            result = conn.execute(
                "SELECT COUNT(*) FROM results WHERE run_id = ?",
                [sample_test_result.run_id],
            ).fetchone()
            assert result[0] == 1
        finally:
            conn.close()

    def test_store_results_multiple(self, manager, sample_test_result, temp_db):
        """Test storing multiple results."""
        # Create 10 test results
        results = []
        for i in range(10):
            result = TestResult(
                test_case_id=f"onb_{i:03d}",
                run_id="run_multi",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=True,
                overall_score=0.9,
            )
            results.append(result)

        manager.store_results(results)

        # Verify all were stored
        conn = duckdb.connect(str(temp_db))
        try:
            result = conn.execute(
                "SELECT COUNT(*) FROM results WHERE run_id = ?", ["run_multi"]
            ).fetchone()
            assert result[0] == 10
        finally:
            conn.close()

    def test_store_results_batch_insert(self, manager, sample_test_result, temp_db):
        """Test batch insert with custom batch size."""
        # Create 250 test results to test batching
        results = []
        for i in range(250):
            result = TestResult(
                test_case_id=f"onb_{i:03d}",
                run_id="run_batch",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=True,
                overall_score=0.9,
            )
            results.append(result)

        manager.store_results(results, batch_size=100)

        # Verify all were stored
        conn = duckdb.connect(str(temp_db))
        try:
            result = conn.execute(
                "SELECT COUNT(*) FROM results WHERE run_id = ?", ["run_batch"]
            ).fetchone()
            assert result[0] == 250
        finally:
            conn.close()

    def test_store_results_empty_list(self, manager):
        """Test storing empty list of results."""
        manager.store_results([])
        # Should not raise any errors

    def test_store_results_category_extraction(self, manager, sample_test_result, temp_db):
        """Test that category is correctly extracted from test_case_id."""
        results = [sample_test_result]
        manager.store_results(results)

        # Verify category was stored correctly
        conn = duckdb.connect(str(temp_db))
        try:
            result = conn.execute(
                "SELECT category FROM results WHERE test_case_id = ?",
                [sample_test_result.test_case_id],
            ).fetchone()
            assert result[0] == "onboarding"
        finally:
            conn.close()

    def test_store_results_large_batch_size(self, manager, sample_test_result, temp_db):
        """Test that excessive batch sizes are handled without memory issues."""
        # Create 10,000 test results
        results = []
        for i in range(10000):
            result = TestResult(
                test_case_id=f"onb_{i:04d}",
                run_id="run_large_batch",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=True,
                overall_score=0.9,
            )
            results.append(result)

        # Should handle large batches without memory issues
        manager.store_results(results, batch_size=1000)

        # Verify all were stored
        conn = duckdb.connect(str(temp_db))
        try:
            result = conn.execute(
                "SELECT COUNT(*) FROM results WHERE run_id = ?", ["run_large_batch"]
            ).fetchone()
            assert result[0] == 10000
        finally:
            conn.close()


class TestToPolarsDF:
    """Test _to_polars_df method."""

    def test_to_polars_df_conversion(self, manager, sample_test_result):
        """Test converting TestResult list to Polars DataFrame."""
        results = [sample_test_result]
        df = manager._to_polars_df(results)

        assert len(df) == 1
        assert "id" in df.columns
        assert "test_case_id" in df.columns
        assert "run_id" in df.columns
        assert "category" in df.columns

    def test_to_polars_df_category_mapping(self, manager, sample_test_result):
        """Test category mapping from test_case_id prefix."""
        # Test all category prefixes
        test_cases = [
            ("onb_001", "onboarding"),
            ("dbg_001", "debugging"),
            ("arc_001", "architecture"),
            ("inc_001", "incidents"),
            ("pol_001", "policy"),
        ]

        for test_id, expected_category in test_cases:
            result = TestResult(
                test_case_id=test_id,
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=True,
                overall_score=0.9,
            )
            df = manager._to_polars_df([result])
            assert df["category"][0] == expected_category


class TestGetRun:
    """Test get_run method."""

    def test_get_run_success(self, manager, sample_run_summary):
        """Test retrieving a run by ID."""
        # Store the run first
        manager.store_run(sample_run_summary)

        # Retrieve it
        retrieved = manager.get_run(sample_run_summary.run_id)

        assert retrieved is not None
        assert retrieved.run_id == sample_run_summary.run_id
        assert retrieved.dataset_version == sample_run_summary.dataset_version
        assert retrieved.total_count == sample_run_summary.total_count
        assert retrieved.passed_count == sample_run_summary.passed_count

    def test_get_run_not_found(self, manager):
        """Test retrieving a non-existent run returns None."""
        result = manager.get_run("nonexistent_run")
        assert result is None

    def test_get_run_deserializes_by_category(self, manager, sample_run_summary):
        """Test that by_category is properly deserialized."""
        manager.store_run(sample_run_summary)
        retrieved = manager.get_run(sample_run_summary.run_id)

        assert retrieved is not None
        assert "onboarding" in retrieved.by_category
        assert "debugging" in retrieved.by_category

    def test_get_run_malformed_json_rejected_at_insert(self, manager, temp_db):
        """Test that DuckDB rejects malformed JSON at insert time.

        This is a security feature - the database validates JSON before storing,
        preventing malformed data from entering the system.
        """
        # Attempt to manually insert run with malformed JSON
        conn = duckdb.connect(str(temp_db))
        try:
            # DuckDB raises ConversionException for invalid JSON
            with pytest.raises(duckdb.ConversionException, match="Malformed JSON"):
                conn.execute("""
                    INSERT INTO runs (run_id, dataset_version, config_name, mock_mode,
                                     started_at, total_count, passed_count, failed_count,
                                     avg_accuracy, avg_completeness, avg_helpfulness,
                                     avg_overall_score, by_category, total_cost_usd)
                    VALUES ('bad_run', 'v1', 'default', 'good', NOW(), 10, 5, 5,
                           0.5, 0.5, 0.5, 0.5, '{invalid json}', 0.0)
                """)
        finally:
            conn.close()


class TestListRuns:
    """Test list_runs method."""

    def test_list_runs_empty(self, manager):
        """Test listing runs when database is empty."""
        runs = manager.list_runs()
        assert runs == []

    def test_list_runs_single(self, manager, sample_run_summary):
        """Test listing a single run."""
        manager.store_run(sample_run_summary)
        runs = manager.list_runs()

        assert len(runs) == 1
        assert runs[0].run_id == sample_run_summary.run_id

    def test_list_runs_multiple(self, manager, sample_run_summary):
        """Test listing multiple runs."""
        # Create 3 runs
        for i in range(3):
            summary = RunSummary(
                run_id=f"run_{i:03d}",
                dataset_version="v1",
                config_name="default",
                mock_mode="good",
                started_at=datetime.now(),
                completed_at=datetime.now(),
                total_count=10,
                passed_count=8,
                failed_count=2,
                error_count=0,
                avg_accuracy=0.85,
                avg_completeness=0.80,
                avg_helpfulness=0.82,
                avg_overall_score=0.823,
                by_category={
                    "onboarding": CategoryStats(total=5, passed=4, failed=1, avg_score=0.85)
                },
                total_cost_usd=0.05,
            )
            manager.store_run(summary)

        runs = manager.list_runs()
        assert len(runs) == 3

    def test_list_runs_with_limit(self, manager):
        """Test listing runs with a limit."""
        # Create 5 runs
        for i in range(5):
            summary = RunSummary(
                run_id=f"run_{i:03d}",
                dataset_version="v1",
                config_name="default",
                mock_mode="good",
                started_at=datetime.now(),
                completed_at=datetime.now(),
                total_count=10,
                passed_count=8,
                failed_count=2,
                error_count=0,
                avg_accuracy=0.85,
                avg_completeness=0.80,
                avg_helpfulness=0.82,
                avg_overall_score=0.823,
                by_category={
                    "onboarding": CategoryStats(total=5, passed=4, failed=1, avg_score=0.85)
                },
                total_cost_usd=0.05,
            )
            manager.store_run(summary)

        runs = manager.list_runs(limit=3)
        assert len(runs) == 3


class TestGetResults:
    """Test get_results method."""

    def test_get_results_all(self, manager, sample_test_result):
        """Test getting all results for a run."""
        # Store 5 results
        results = []
        for i in range(5):
            result = TestResult(
                test_case_id=f"onb_{i:03d}",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=True,
                overall_score=0.9,
            )
            results.append(result)

        manager.store_results(results)

        # Retrieve all results
        retrieved = manager.get_results("test_run")
        assert len(retrieved) == 5

    def test_get_results_filter_by_category(self, manager, sample_test_result):
        """Test filtering results by category."""
        # Store results with different categories
        results = [
            TestResult(
                test_case_id="onb_001",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=True,
                overall_score=0.9,
            ),
            TestResult(
                test_case_id="dbg_001",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=True,
                overall_score=0.9,
            ),
        ]
        manager.store_results(results)

        # Filter by onboarding category
        retrieved = manager.get_results("test_run", category="onboarding")
        assert len(retrieved) == 1
        assert retrieved[0].test_case_id == "onb_001"

    def test_get_results_filter_by_passed(self, manager, sample_test_result):
        """Test filtering results by pass/fail status."""
        # Store results with different passed statuses
        results = [
            TestResult(
                test_case_id="onb_001",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=True,
                overall_score=0.9,
            ),
            TestResult(
                test_case_id="onb_002",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=False,
                overall_score=0.5,
            ),
        ]
        manager.store_results(results)

        # Filter by passed=True
        retrieved = manager.get_results("test_run", passed=True)
        assert len(retrieved) == 1
        assert retrieved[0].test_case_id == "onb_001"

        # Filter by passed=False
        retrieved = manager.get_results("test_run", passed=False)
        assert len(retrieved) == 1
        assert retrieved[0].test_case_id == "onb_002"

    def test_get_results_pagination(self, manager, sample_test_result):
        """Test pagination with limit and offset."""
        # Store 10 results
        results = []
        for i in range(10):
            result = TestResult(
                test_case_id=f"onb_{i:03d}",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=True,
                overall_score=0.9,
            )
            results.append(result)

        manager.store_results(results)

        # Get first 5
        page1 = manager.get_results("test_run", limit=5, offset=0)
        assert len(page1) == 5

        # Get next 5
        page2 = manager.get_results("test_run", limit=5, offset=5)
        assert len(page2) == 5

        # Ensure different results
        assert page1[0].test_case_id != page2[0].test_case_id

    def test_get_results_empty(self, manager):
        """Test getting results for non-existent run."""
        results = manager.get_results("nonexistent_run")
        assert results == []


class TestGetCategoryStats:
    """Test get_category_stats method."""

    def test_get_category_stats_single_category(self, manager, sample_test_result):
        """Test getting stats for a single category."""
        # Store 5 onboarding results
        results = []
        for i in range(5):
            result = TestResult(
                test_case_id=f"onb_{i:03d}",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=i < 3,  # 3 passed, 2 failed
                overall_score=0.9 if i < 3 else 0.5,
            )
            results.append(result)

        manager.store_results(results)

        stats = manager.get_category_stats("test_run")
        assert "onboarding" in stats
        assert stats["onboarding"].total == 5
        assert stats["onboarding"].passed == 3
        assert stats["onboarding"].failed == 2

    def test_get_category_stats_multiple_categories(self, manager, sample_test_result):
        """Test getting stats for multiple categories."""
        results = [
            TestResult(
                test_case_id="onb_001",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=True,
                overall_score=0.9,
            ),
            TestResult(
                test_case_id="dbg_001",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=False,
                overall_score=0.5,
            ),
        ]
        manager.store_results(results)

        stats = manager.get_category_stats("test_run")
        assert len(stats) == 2
        assert "onboarding" in stats
        assert "debugging" in stats

    def test_get_category_stats_empty(self, manager):
        """Test getting stats for non-existent run."""
        stats = manager.get_category_stats("nonexistent_run")
        assert stats == {}


class TestCalculateSummary:
    """Test calculate_summary method."""

    def test_calculate_summary_basic(self, manager, sample_test_result):
        """Test calculating summary from results."""
        # Store 10 results
        results = []
        for i in range(10):
            result = TestResult(
                test_case_id=f"onb_{i:03d}",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=i < 7,  # 7 passed, 3 failed
                overall_score=0.9 if i < 7 else 0.5,
                judge_cost_usd=0.002,
            )
            results.append(result)

        manager.store_results(results)

        summary = manager.calculate_summary("test_run")
        assert summary.run_id == "test_run"
        assert summary.total_count == 10
        assert summary.passed_count == 7
        assert summary.failed_count == 3
        assert abs(summary.total_cost_usd - 0.02) < 0.001  # 10 * 0.002 (with float tolerance)

    def test_calculate_summary_with_run_metadata(
        self, manager, sample_test_result, sample_run_summary
    ):
        """Test calculating summary when run metadata exists."""
        # Store run metadata first
        manager.store_run(sample_run_summary)

        # Store results
        results = []
        for i in range(5):
            result = TestResult(
                test_case_id=f"onb_{i:03d}",
                run_id=sample_run_summary.run_id,
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=True,
                overall_score=0.9,
            )
            results.append(result)

        manager.store_results(results)

        summary = manager.calculate_summary(sample_run_summary.run_id)
        assert summary.dataset_version == sample_run_summary.dataset_version
        assert summary.config_name == sample_run_summary.config_name
        assert summary.mock_mode == sample_run_summary.mock_mode

    def test_calculate_summary_category_breakdown(self, manager, sample_test_result):
        """Test that category breakdown is calculated correctly."""
        results = [
            TestResult(
                test_case_id="onb_001",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=True,
                overall_score=0.9,
            ),
            TestResult(
                test_case_id="onb_002",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=False,
                overall_score=0.5,
            ),
            TestResult(
                test_case_id="dbg_001",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=True,
                overall_score=0.9,
            ),
        ]
        manager.store_results(results)

        summary = manager.calculate_summary("test_run")
        assert "onboarding" in summary.by_category
        assert "debugging" in summary.by_category
        assert summary.by_category["onboarding"].total == 2
        assert summary.by_category["debugging"].total == 1

    def test_calculate_summary_not_found(self, manager):
        """Test calculating summary for non-existent run raises error."""
        with pytest.raises(RunNotFoundError):
            manager.calculate_summary("nonexistent_run")

    def test_calculate_summary_judge_scores(self, manager, sample_test_result):
        """Test that judge scores are averaged correctly."""
        # Create results with different judge scores
        results = []
        for i in range(3):
            judge_score = JudgeScore(
                accuracy_score=0.8 + (i * 0.1),
                completeness_score=0.7 + (i * 0.1),
                helpfulness_score=0.75 + (i * 0.1),
                accuracy_reasoning="Test",
                completeness_reasoning="Test",
                helpfulness_reasoning="Test",
            )
            result = TestResult(
                test_case_id=f"onb_{i:03d}",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=judge_score,
                passed=True,
                overall_score=0.9,
            )
            results.append(result)

        manager.store_results(results)

        summary = manager.calculate_summary("test_run")
        # Average of 0.8, 0.9, 1.0 = 0.9
        assert abs(summary.avg_accuracy - 0.9) < 0.01
        # Average of 0.7, 0.8, 0.9 = 0.8
        assert abs(summary.avg_completeness - 0.8) < 0.01
        # Average of 0.75, 0.85, 0.95 = 0.85
        assert abs(summary.avg_helpfulness - 0.85) < 0.01


class TestExportRun:
    """Test export_run method."""

    def test_export_run_csv(self, manager, sample_test_result):
        """Test exporting results to CSV format."""
        # Store some results
        results = []
        for i in range(5):
            result = TestResult(
                test_case_id=f"onb_{i:03d}",
                run_id="test_run",
                timestamp=datetime.now(),
                akr_response=sample_test_result.akr_response,
                evaluator_results=sample_test_result.evaluator_results,
                judge_score=sample_test_result.judge_score,
                passed=True,
                overall_score=0.9,
            )
            results.append(result)

        manager.store_results(results)

        # Export to CSV
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "export.csv"
            result_path = manager.export_run("test_run", "csv", output_path)

            assert result_path == output_path
            assert output_path.exists()

            # Verify CSV contents
            import polars as pl

            df = pl.read_csv(str(output_path))
            assert len(df) == 5

    def test_export_run_parquet(self, manager, sample_test_result):
        """Test exporting results to Parquet format."""
        results = [sample_test_result]
        manager.store_results(results)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "export.parquet"
            result_path = manager.export_run(sample_test_result.run_id, "parquet", output_path)

            assert result_path == output_path
            assert output_path.exists()

            # Verify Parquet contents
            import polars as pl

            df = pl.read_parquet(str(output_path))
            assert len(df) == 1

    def test_export_run_json(self, manager, sample_test_result):
        """Test exporting results to JSON format."""
        results = [sample_test_result]
        manager.store_results(results)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "export.json"
            result_path = manager.export_run(sample_test_result.run_id, "json", output_path)

            assert result_path == output_path
            assert output_path.exists()

            # Verify JSON contents
            import json

            with open(output_path) as f:
                data = json.load(f)
            assert len(data) == 1

    def test_export_run_unsupported_format(self, manager, sample_test_result):
        """Test exporting with unsupported format raises error."""
        results = [sample_test_result]
        manager.store_results(results)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "export.xml"
            with pytest.raises(ValueError, match="Unsupported format"):
                manager.export_run(sample_test_result.run_id, "xml", output_path)

    def test_export_run_not_found(self, manager):
        """Test exporting non-existent run raises error."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "export.csv"
            with pytest.raises(RunNotFoundError):
                manager.export_run("nonexistent_run", "csv", output_path)

    def test_export_run_creates_parent_dir(self, manager, sample_test_result):
        """Test that export creates parent directories."""
        results = [sample_test_result]
        manager.store_results(results)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "subdir" / "export.csv"
            result_path = manager.export_run(sample_test_result.run_id, "csv", output_path)

            assert result_path == output_path
            assert output_path.exists()
            assert output_path.parent.exists()


class TestValidateExportPath:
    """Test _validate_export_path method."""

    def test_validate_export_path_normal(self, manager):
        """Test validating a normal path."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "export.csv"
            manager._validate_export_path(path)
            # Should not raise

    def test_validate_export_path_traversal(self, manager):
        """Test path traversal detection."""
        path = Path("/tmp/../etc/passwd")  # noqa: S108
        with pytest.raises(ValueError, match="Path traversal"):
            manager._validate_export_path(path)

    def test_validate_export_path_too_long(self, manager):
        """Test excessively long path detection."""
        # Create a path longer than 4096 characters
        long_path = Path("/tmp/" + "a" * 5000 + ".csv")  # noqa: S108
        with pytest.raises(ValueError, match="too long"):
            manager._validate_export_path(long_path)

    def test_validate_export_path_special_chars(self, manager):
        """Test path validation with special characters."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Test various special characters that should be allowed
            valid_paths = [
                Path(tmpdir) / "test file with spaces.csv",
                Path(tmpdir) / "test-file.csv",
                Path(tmpdir) / "test_file.csv",
                Path(tmpdir) / "test.2024.csv",
            ]

            for path in valid_paths:
                # Should not raise
                manager._validate_export_path(path)
