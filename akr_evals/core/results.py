"""Results management with DuckDB storage."""

import json
import uuid
from pathlib import Path

import duckdb
import polars as pl
import structlog

from akr_evals.core.schemas import (
    AKRResponse,
    Category,
    CategoryStats,
    EvaluatorResult,
    JudgeScore,
    RunSummary,
    TestResult,
)

logger = structlog.get_logger()


class ResultsManagerError(Exception):
    """Base exception for ResultsManager."""

    pass


class RunNotFoundError(ResultsManagerError):
    """Raised when a run is not found."""

    pass


class DuplicateRunError(ResultsManagerError):
    """Raised when attempting to store a run that already exists."""

    pass


class ResultsManager:
    """Manages storage and retrieval of evaluation results using DuckDB.

    Provides efficient storage, querying, and aggregation of evaluation results
    with batch insert support via Polars for high performance.

    Attributes:
        db_path: Path to the DuckDB database file
    """

    def __init__(self, db_path: Path | str | None = None) -> None:
        """Initialize ResultsManager.

        Args:
            db_path: Path to DuckDB database file. Defaults to data/akr-evals.duckdb
        """
        if db_path is None:
            db_path = Path("data/akr-evals.duckdb")
        self.db_path = Path(db_path)
        logger.info("results_manager_initialized", db_path=str(self.db_path))
        self._ensure_db()

    def _ensure_db(self) -> None:
        """Ensure database and tables exist."""
        # Create parent directory if it doesn't exist
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        # Initialize database
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema.

        Creates tables and indexes if they don't already exist.
        """
        conn = duckdb.connect(str(self.db_path))

        try:
            # Create runs table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS runs (
                    run_id VARCHAR PRIMARY KEY,
                    dataset_version VARCHAR NOT NULL,
                    config_name VARCHAR NOT NULL,
                    mock_mode VARCHAR NOT NULL,
                    started_at TIMESTAMP NOT NULL,
                    completed_at TIMESTAMP,
                    total_count INTEGER NOT NULL,
                    passed_count INTEGER NOT NULL,
                    failed_count INTEGER NOT NULL,
                    error_count INTEGER NOT NULL DEFAULT 0,
                    avg_accuracy DOUBLE NOT NULL,
                    avg_completeness DOUBLE NOT NULL,
                    avg_helpfulness DOUBLE NOT NULL,
                    avg_overall_score DOUBLE NOT NULL,
                    by_category JSON NOT NULL,
                    total_cost_usd DOUBLE NOT NULL DEFAULT 0.0
                )
            """)

            # Create results table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS results (
                    id VARCHAR PRIMARY KEY,
                    test_case_id VARCHAR NOT NULL,
                    run_id VARCHAR NOT NULL,
                    timestamp TIMESTAMP NOT NULL,
                    akr_response JSON NOT NULL,
                    evaluator_results JSON NOT NULL,
                    judge_score JSON,
                    passed BOOLEAN NOT NULL,
                    overall_score DOUBLE NOT NULL,
                    judge_input_tokens INTEGER NOT NULL DEFAULT 0,
                    judge_output_tokens INTEGER NOT NULL DEFAULT 0,
                    judge_cost_usd DOUBLE NOT NULL DEFAULT 0.0,
                    category VARCHAR NOT NULL
                )
            """)

            # Create indexes for efficient querying
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_results_run_id
                ON results(run_id)
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_results_category
                ON results(category)
            """)

            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_results_passed
                ON results(passed)
            """)

            logger.info("database_initialized", db_path=str(self.db_path))

        finally:
            conn.close()

    def _serialize_for_db(self, obj: object) -> str:
        """Serialize Pydantic model, dict, or list to JSON string.

        Args:
            obj: Object to serialize (Pydantic model, dict, list, or primitive)

        Returns:
            JSON string representation
        """
        if hasattr(obj, "model_dump"):
            # Pydantic model - use model_dump with mode='json'
            return json.dumps(obj.model_dump(mode="json"))
        if isinstance(obj, dict):
            # Dict that may contain Pydantic models
            serialized_dict = {}
            for key, value in obj.items():
                if hasattr(value, "model_dump"):
                    serialized_dict[key] = value.model_dump(mode="json")
                else:
                    serialized_dict[key] = value
            return json.dumps(serialized_dict)
        if isinstance(obj, list):
            # List that may contain Pydantic models
            serialized_list = []
            for item in obj:
                if hasattr(item, "model_dump"):
                    serialized_list.append(item.model_dump(mode="json"))
                else:
                    serialized_list.append(item)
            return json.dumps(serialized_list)
        return json.dumps(obj)

    def store_run(self, summary: RunSummary) -> str:
        """Store a run summary.

        Args:
            summary: RunSummary object to store

        Returns:
            The run_id of the stored run

        Raises:
            DuplicateRunError: If a run with this ID already exists
        """
        conn = duckdb.connect(str(self.db_path))

        try:
            # Check if run already exists
            existing = conn.execute(
                "SELECT COUNT(*) FROM runs WHERE run_id = ?", [summary.run_id]
            ).fetchone()

            if existing and existing[0] > 0:
                msg = f"Run {summary.run_id} already exists"
                raise DuplicateRunError(msg)

            # Insert the run
            conn.execute(
                """
                INSERT INTO runs (
                    run_id, dataset_version, config_name, mock_mode,
                    started_at, completed_at, total_count, passed_count,
                    failed_count, error_count, avg_accuracy, avg_completeness,
                    avg_helpfulness, avg_overall_score, by_category, total_cost_usd
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    summary.run_id,
                    summary.dataset_version,
                    summary.config_name,
                    summary.mock_mode,
                    summary.started_at,
                    summary.completed_at,
                    summary.total_count,
                    summary.passed_count,
                    summary.failed_count,
                    summary.error_count,
                    summary.avg_accuracy,
                    summary.avg_completeness,
                    summary.avg_helpfulness,
                    summary.avg_overall_score,
                    self._serialize_for_db(summary.by_category),
                    summary.total_cost_usd,
                ],
            )

            logger.info("run_stored", run_id=summary.run_id, total_count=summary.total_count)
            return summary.run_id

        finally:
            conn.close()

    def store_results(self, results: list[TestResult], batch_size: int = 100) -> None:
        """Store test results using batch insert with Polars.

        Args:
            results: List of TestResult objects to store
            batch_size: Number of rows per batch (default: 100)

        Raises:
            ResultsManagerError: If storage fails
        """
        if not results:
            logger.warning("no_results_to_store")
            return

        conn = duckdb.connect(str(self.db_path))

        try:
            # Convert results to Polars DataFrame for efficient batch insert
            df = self._to_polars_df(results)

            # Insert in batches
            total_rows = len(df)
            for i in range(0, total_rows, batch_size):
                batch_df = df[i : i + batch_size]

                # Use DuckDB's Polars integration for efficient insert
                conn.execute("INSERT INTO results SELECT * FROM batch_df")

                logger.debug(
                    "batch_inserted",
                    batch_num=i // batch_size + 1,
                    rows=len(batch_df),
                    total=total_rows,
                )

            logger.info("results_stored", count=len(results), run_id=results[0].run_id)

        finally:
            conn.close()

    def _to_polars_df(self, results: list[TestResult]) -> pl.DataFrame:
        """Convert TestResult list to Polars DataFrame.

        Args:
            results: List of TestResult objects

        Returns:
            Polars DataFrame with columns matching results table schema
        """

        # Extract category from test_case_id (e.g., "onb_001" -> "onboarding")
        def extract_category(test_case_id: str) -> str:
            """Extract category from test case ID."""
            prefix = test_case_id.split("_")[0]
            # Map prefix to category
            prefix_map = {
                "onb": Category.ONBOARDING.value,
                "dbg": Category.DEBUGGING.value,
                "arc": Category.ARCHITECTURE.value,
                "inc": Category.INCIDENTS.value,
                "pol": Category.POLICY.value,
            }
            return prefix_map.get(prefix, "unknown")

        # Build data dictionary
        data = {
            "id": [str(uuid.uuid4()) for _ in results],  # Generate unique ID for each row
            "test_case_id": [r.test_case_id for r in results],
            "run_id": [r.run_id for r in results],
            "timestamp": [r.timestamp for r in results],
            "akr_response": [self._serialize_for_db(r.akr_response) for r in results],
            "evaluator_results": [self._serialize_for_db(r.evaluator_results) for r in results],
            "judge_score": [
                self._serialize_for_db(r.judge_score) if r.judge_score else None for r in results
            ],
            "passed": [r.passed for r in results],
            "overall_score": [r.overall_score for r in results],
            "judge_input_tokens": [r.judge_input_tokens for r in results],
            "judge_output_tokens": [r.judge_output_tokens for r in results],
            "judge_cost_usd": [r.judge_cost_usd for r in results],
            "category": [extract_category(r.test_case_id) for r in results],
        }

        return pl.DataFrame(data)

    def get_run(self, run_id: str) -> RunSummary | None:
        """Get a run summary by ID.

        Args:
            run_id: Run ID to retrieve

        Returns:
            RunSummary if found, None otherwise
        """
        conn = duckdb.connect(str(self.db_path))

        try:
            result = conn.execute(
                """
                SELECT run_id, dataset_version, config_name, mock_mode,
                       started_at, completed_at, total_count, passed_count,
                       failed_count, error_count, avg_accuracy, avg_completeness,
                       avg_helpfulness, avg_overall_score, by_category, total_cost_usd
                FROM runs
                WHERE run_id = ?
                """,
                [run_id],
            ).fetchone()

            if result is None:
                return None

            # Deserialize by_category JSON to dict
            by_category_dict = json.loads(result[14])

            return RunSummary(
                run_id=result[0],
                dataset_version=result[1],
                config_name=result[2],
                mock_mode=result[3],
                started_at=result[4],
                completed_at=result[5],
                total_count=result[6],
                passed_count=result[7],
                failed_count=result[8],
                error_count=result[9],
                avg_accuracy=result[10],
                avg_completeness=result[11],
                avg_helpfulness=result[12],
                avg_overall_score=result[13],
                by_category=by_category_dict,
                total_cost_usd=result[15],
            )

        finally:
            conn.close()

    def list_runs(self, limit: int = 20) -> list[RunSummary]:
        """List recent runs.

        Args:
            limit: Maximum number of runs to return (default: 20)

        Returns:
            List of RunSummary objects, sorted by started_at descending
        """
        conn = duckdb.connect(str(self.db_path))

        try:
            results = conn.execute(
                """
                SELECT run_id, dataset_version, config_name, mock_mode,
                       started_at, completed_at, total_count, passed_count,
                       failed_count, error_count, avg_accuracy, avg_completeness,
                       avg_helpfulness, avg_overall_score, by_category, total_cost_usd
                FROM runs
                ORDER BY started_at DESC
                LIMIT ?
                """,
                [limit],
            ).fetchall()

            summaries = []
            for result in results:
                by_category_dict = json.loads(result[14])
                summary = RunSummary(
                    run_id=result[0],
                    dataset_version=result[1],
                    config_name=result[2],
                    mock_mode=result[3],
                    started_at=result[4],
                    completed_at=result[5],
                    total_count=result[6],
                    passed_count=result[7],
                    failed_count=result[8],
                    error_count=result[9],
                    avg_accuracy=result[10],
                    avg_completeness=result[11],
                    avg_helpfulness=result[12],
                    avg_overall_score=result[13],
                    by_category=by_category_dict,
                    total_cost_usd=result[15],
                )
                summaries.append(summary)

            return summaries

        finally:
            conn.close()

    def get_results(
        self,
        run_id: str,
        category: str | None = None,
        passed: bool | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[TestResult]:
        """Get test results with optional filtering.

        Args:
            run_id: Run ID to filter by
            category: Optional category filter
            passed: Optional pass/fail filter
            limit: Maximum number of results (default: 100)
            offset: Offset for pagination (default: 0)

        Returns:
            List of TestResult objects
        """
        conn = duckdb.connect(str(self.db_path))

        try:
            # Build query with optional filters
            query = """
                SELECT test_case_id, run_id, timestamp, akr_response,
                       evaluator_results, judge_score, passed, overall_score,
                       judge_input_tokens, judge_output_tokens, judge_cost_usd
                FROM results
                WHERE run_id = ?
            """
            params: list[str | bool | int] = [run_id]

            if category is not None:
                query += " AND category = ?"
                params.append(category)

            if passed is not None:
                query += " AND passed = ?"
                params.append(passed)

            query += " ORDER BY timestamp ASC LIMIT ? OFFSET ?"
            params.extend([limit, offset])

            results = conn.execute(query, params).fetchall()

            test_results = []
            for result in results:
                # Deserialize JSON fields
                akr_response = AKRResponse(**json.loads(result[3]))
                evaluator_results = [EvaluatorResult(**r) for r in json.loads(result[4])]
                judge_score = JudgeScore(**json.loads(result[5])) if result[5] else None

                test_result = TestResult(
                    test_case_id=result[0],
                    run_id=result[1],
                    timestamp=result[2],
                    akr_response=akr_response,
                    evaluator_results=evaluator_results,
                    judge_score=judge_score,
                    passed=result[6],
                    overall_score=result[7],
                    judge_input_tokens=result[8],
                    judge_output_tokens=result[9],
                    judge_cost_usd=result[10],
                )
                test_results.append(test_result)

            return test_results

        finally:
            conn.close()

    def get_category_stats(self, run_id: str) -> dict[str, CategoryStats]:
        """Get statistics per category for a run.

        Args:
            run_id: Run ID to calculate stats for

        Returns:
            Dictionary mapping category names to CategoryStats objects
        """
        conn = duckdb.connect(str(self.db_path))

        try:
            results = conn.execute(
                """
                SELECT
                    category,
                    COUNT(*) as total,
                    SUM(CASE WHEN passed THEN 1 ELSE 0 END) as passed,
                    COUNT(*) - SUM(CASE WHEN passed THEN 1 ELSE 0 END) as failed,
                    AVG(overall_score) as avg_score
                FROM results
                WHERE run_id = ?
                GROUP BY category
                """,
                [run_id],
            ).fetchall()

            category_stats = {}
            for result in results:
                category_stats[result[0]] = CategoryStats(
                    total=result[1],
                    passed=result[2],
                    failed=result[3],
                    avg_score=result[4],
                )

            return category_stats

        finally:
            conn.close()

    def calculate_summary(self, run_id: str) -> RunSummary:
        """Calculate summary statistics for a run.

        This method aggregates results from the results table to compute
        a RunSummary. Useful for recalculating summaries or when a run
        was stored without a summary.

        Args:
            run_id: Run ID to calculate summary for

        Returns:
            RunSummary with aggregated statistics

        Raises:
            RunNotFoundError: If no results exist for the run_id
        """
        conn = duckdb.connect(str(self.db_path))

        try:
            # Get overall statistics
            overall_stats = conn.execute(
                """
                SELECT
                    COUNT(*) as total,
                    SUM(CASE WHEN passed THEN 1 ELSE 0 END) as passed,
                    COUNT(*) - SUM(CASE WHEN passed THEN 1 ELSE 0 END) as failed,
                    MIN(timestamp) as started_at,
                    MAX(timestamp) as completed_at,
                    SUM(judge_cost_usd) as total_cost
                FROM results
                WHERE run_id = ?
                """,
                [run_id],
            ).fetchone()

            if overall_stats is None or overall_stats[0] == 0:
                msg = f"No results found for run_id: {run_id}"
                raise RunNotFoundError(msg)

            # Get score averages (only for records with judge_score)
            score_stats = conn.execute(
                """
                SELECT
                    AVG(
                        CAST(
                            json_extract(judge_score, '$.accuracy_score')
                            AS DOUBLE
                        )
                    ) as avg_accuracy,
                    AVG(
                        CAST(
                            json_extract(judge_score, '$.completeness_score')
                            AS DOUBLE
                        )
                    ) as avg_completeness,
                    AVG(
                        CAST(
                            json_extract(judge_score, '$.helpfulness_score')
                            AS DOUBLE
                        )
                    ) as avg_helpfulness,
                    AVG(overall_score) as avg_overall_score
                FROM results
                WHERE run_id = ? AND judge_score IS NOT NULL
                """,
                [run_id],
            ).fetchone()

            # Get category breakdown
            category_stats = self.get_category_stats(run_id)

            # Get run metadata (if exists in runs table, otherwise use defaults)
            run_meta = conn.execute(
                """
                SELECT dataset_version, config_name, mock_mode
                FROM runs
                WHERE run_id = ?
                """,
                [run_id],
            ).fetchone()

            if run_meta:
                dataset_version = run_meta[0]
                config_name = run_meta[1]
                mock_mode = run_meta[2]
            else:
                dataset_version = "unknown"
                config_name = "default"
                mock_mode = "unknown"

            return RunSummary(
                run_id=run_id,
                dataset_version=dataset_version,
                config_name=config_name,
                mock_mode=mock_mode,
                started_at=overall_stats[3],
                completed_at=overall_stats[4],
                total_count=overall_stats[0],
                passed_count=overall_stats[1],
                failed_count=overall_stats[2],
                error_count=0,  # Not tracking errors separately in results table
                avg_accuracy=score_stats[0] if score_stats[0] is not None else 0.0,
                avg_completeness=score_stats[1] if score_stats[1] is not None else 0.0,
                avg_helpfulness=score_stats[2] if score_stats[2] is not None else 0.0,
                avg_overall_score=score_stats[3] if score_stats[3] is not None else 0.0,
                by_category=category_stats,
                total_cost_usd=overall_stats[5] if overall_stats[5] is not None else 0.0,
            )

        finally:
            conn.close()

    def export_run(self, run_id: str, format: str, path: Path | str) -> Path:  # noqa: A002
        """Export run results to a file.

        Args:
            run_id: Run ID to export
            format: Export format ('csv', 'parquet', 'json')
            path: Output file path

        Returns:
            Path to the exported file

        Raises:
            ValueError: If format is not supported or path is invalid
            RunNotFoundError: If run has no results
        """
        # Validate format
        supported_formats = {"csv", "parquet", "json"}
        if format not in supported_formats:
            msg = f"Unsupported format: {format}. Must be one of {supported_formats}"
            raise ValueError(msg)

        # Validate and sanitize path
        output_path = Path(path)
        self._validate_export_path(output_path)

        # Create parent directory if it doesn't exist
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Get results as Polars DataFrame
        conn = duckdb.connect(str(self.db_path))

        try:
            # Query all results for the run
            query = """
                SELECT
                    test_case_id,
                    run_id,
                    timestamp,
                    category,
                    passed,
                    overall_score,
                    judge_input_tokens,
                    judge_output_tokens,
                    judge_cost_usd,
                    akr_response,
                    evaluator_results,
                    judge_score
                FROM results
                WHERE run_id = ?
                ORDER BY timestamp ASC
            """

            # Use DuckDB to Polars conversion
            df = conn.execute(query, [run_id]).pl()

            if len(df) == 0:
                msg = f"No results found for run_id: {run_id}"
                raise RunNotFoundError(msg)

            # Export based on format
            if format == "csv":
                df.write_csv(str(output_path))
            elif format == "parquet":
                df.write_parquet(str(output_path))
            elif format == "json":
                df.write_json(str(output_path))

            logger.info(
                "results_exported",
                run_id=run_id,
                format=format,
                path=str(output_path),
                rows=len(df),
            )

            return output_path

        finally:
            conn.close()

    def _validate_export_path(self, path: Path) -> None:
        """Validate export path for security.

        Args:
            path: Path to validate

        Raises:
            ValueError: If path contains path traversal or other security issues
        """
        # Check for path traversal
        try:
            # Resolve to absolute path and check if it's within allowed bounds
            resolved = path.resolve()

            # Check for path traversal patterns
            path_str = str(path)
            if ".." in path_str:
                msg = "Path traversal detected in export path"
                raise ValueError(msg)

            # Check path length (prevent excessively long paths)
            if len(str(resolved)) > 4096:
                msg = "Export path too long"
                raise ValueError(msg)

        except (OSError, RuntimeError) as e:
            msg = f"Invalid export path: {e}"
            raise ValueError(msg) from e

    def close(self) -> None:
        """Close database connection.

        Note: DuckDB connections are created per-operation, so this is a no-op.
        Included for API consistency.
        """
        logger.info("results_manager_closed", db_path=str(self.db_path))
