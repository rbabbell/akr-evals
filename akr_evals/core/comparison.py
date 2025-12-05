"""Comparison engine for analyzing evaluation run differences."""

import structlog
from scipy import stats

from akr_evals.core.results import ResultsManager, RunNotFoundError
from akr_evals.core.schemas import RunComparison, RunSummary, TestResult

logger = structlog.get_logger()


class ComparisonEngineError(Exception):
    """Base exception for ComparisonEngine."""

    pass


class ComparisonEngine:
    """Engine for comparing evaluation runs and detecting regressions.

    The ComparisonEngine analyzes differences between two evaluation runs:
    - Pass rate changes
    - Average score changes
    - Statistical significance testing
    - Flipped test cases (pass→fail, fail→pass)
    - Per-category analysis

    Features:
    - Chi-squared test for pass rate significance
    - T-test for score significance
    - Detailed category-level comparison
    - Regression detection
    """

    def __init__(
        self,
        results_manager: ResultsManager | None = None,
        significance_threshold: float = 0.05,
    ) -> None:
        """Initialize ComparisonEngine.

        Args:
            results_manager: Manager for retrieving results. If None, creates default.
            significance_threshold: P-value threshold for significance (default 0.05)

        Raises:
            ValueError: If significance_threshold is not in valid range (0.0-1.0)
        """
        if not 0.0 < significance_threshold < 1.0:
            msg = f"Significance threshold must be between 0 and 1, got {significance_threshold}"
            raise ValueError(msg)

        self.results_manager = results_manager if results_manager is not None else ResultsManager()
        self.significance_threshold = significance_threshold

        logger.info(
            "comparison_engine_initialized",
            significance_threshold=significance_threshold,
        )

    def _calculate_pass_rate_significance(
        self,
        baseline_passed: int,
        baseline_total: int,
        comparison_passed: int,
        comparison_total: int,
    ) -> tuple[bool, float]:
        """Calculate statistical significance of pass rate difference using chi-squared test.

        Args:
            baseline_passed: Number of passed tests in baseline
            baseline_total: Total tests in baseline
            comparison_passed: Number of passed tests in comparison
            comparison_total: Total tests in comparison

        Returns:
            Tuple of (is_significant, p_value)
        """
        # Build contingency table
        # [[baseline_passed, baseline_failed],
        #  [comparison_passed, comparison_failed]]
        contingency_table = [
            [baseline_passed, baseline_total - baseline_passed],
            [comparison_passed, comparison_total - comparison_passed],
        ]

        # Chi-squared test
        try:
            chi2, p_value, dof, expected = stats.chi2_contingency(contingency_table)
            is_significant = p_value < self.significance_threshold

            logger.debug(
                "chi_squared_test",
                chi2=chi2,
                p_value=p_value,
                dof=dof,
                is_significant=is_significant,
            )

            return is_significant, p_value
        except Exception as e:
            # If test fails (e.g., not enough data), assume not significant
            logger.warning("chi_squared_test_failed", error=str(e))
            return False, 1.0

    def _calculate_score_significance(
        self,
        baseline_scores: list[float],
        comparison_scores: list[float],
    ) -> tuple[bool, float]:
        """Calculate statistical significance of score difference using t-test.

        Args:
            baseline_scores: Scores from baseline run
            comparison_scores: Scores from comparison run

        Returns:
            Tuple of (is_significant, p_value)
        """
        # Independent samples t-test
        try:
            if len(baseline_scores) < 2 or len(comparison_scores) < 2:
                # Not enough data for t-test
                return False, 1.0

            t_stat, p_value = stats.ttest_ind(baseline_scores, comparison_scores)
            is_significant = p_value < self.significance_threshold

            logger.debug(
                "t_test",
                t_stat=t_stat,
                p_value=p_value,
                is_significant=is_significant,
            )

            return is_significant, p_value
        except Exception as e:
            # If test fails, assume not significant
            logger.warning("t_test_failed", error=str(e))
            return False, 1.0

    def _find_flipped_cases(
        self,
        baseline_results: list[TestResult],
        comparison_results: list[TestResult],
    ) -> tuple[list[str], list[str]]:
        """Find test cases where pass/fail status changed.

        Args:
            baseline_results: Results from baseline run
            comparison_results: Results from comparison run

        Returns:
            Tuple of (passed_to_failed, failed_to_passed) test case IDs
        """
        # Build lookup maps
        baseline_map = {r.test_case_id: r.passed for r in baseline_results}
        comparison_map = {r.test_case_id: r.passed for r in comparison_results}

        # Find common test cases
        common_ids = set(baseline_map.keys()) & set(comparison_map.keys())

        passed_to_failed = []
        failed_to_passed = []

        for test_id in common_ids:
            baseline_passed = baseline_map[test_id]
            comparison_passed = comparison_map[test_id]

            if baseline_passed and not comparison_passed:
                passed_to_failed.append(test_id)
            elif not baseline_passed and comparison_passed:
                failed_to_passed.append(test_id)

        # Sort for consistency
        passed_to_failed.sort()
        failed_to_passed.sort()

        logger.info(
            "flipped_cases_detected",
            passed_to_failed_count=len(passed_to_failed),
            failed_to_passed_count=len(failed_to_passed),
        )

        return passed_to_failed, failed_to_passed

    def _calculate_category_deltas(
        self,
        baseline_summary: RunSummary,
        comparison_summary: RunSummary,
    ) -> dict[str, float]:
        """Calculate score deltas per category.

        Args:
            baseline_summary: Summary from baseline run
            comparison_summary: Summary from comparison run

        Returns:
            Dictionary mapping category name to score delta
        """
        category_deltas = {}

        # Get all categories from both runs
        all_categories = set(baseline_summary.by_category.keys()) | set(
            comparison_summary.by_category.keys()
        )

        for category in all_categories:
            baseline_stats = baseline_summary.by_category.get(category)
            comparison_stats = comparison_summary.by_category.get(category)

            if baseline_stats and comparison_stats:
                # Both runs have this category
                delta = comparison_stats.avg_score - baseline_stats.avg_score
            elif comparison_stats:
                # Only comparison has this category (new category)
                delta = comparison_stats.avg_score
            elif baseline_stats:
                # Only baseline has this category (category removed)
                delta = -baseline_stats.avg_score
            else:
                # Should not happen
                delta = 0.0

            category_deltas[category] = delta

        return category_deltas

    def compare(
        self,
        baseline_run_id: str,
        comparison_run_id: str,
    ) -> RunComparison:
        """Compare two evaluation runs.

        Args:
            baseline_run_id: ID of baseline run
            comparison_run_id: ID of comparison run

        Returns:
            RunComparison with detailed analysis

        Raises:
            RunNotFoundError: If either run is not found
            ComparisonEngineError: If comparison fails
        """
        logger.info(
            "comparison_started",
            baseline_run_id=baseline_run_id,
            comparison_run_id=comparison_run_id,
        )

        try:
            # Load run summaries
            baseline_summary = self.results_manager.get_run(baseline_run_id)
            comparison_summary = self.results_manager.get_run(comparison_run_id)

            if baseline_summary is None:
                msg = f"Baseline run not found: {baseline_run_id}"
                raise RunNotFoundError(msg)

            if comparison_summary is None:
                msg = f"Comparison run not found: {comparison_run_id}"
                raise RunNotFoundError(msg)

            # Calculate pass rate delta
            baseline_pass_rate = baseline_summary.pass_rate
            comparison_pass_rate = comparison_summary.pass_rate
            pass_rate_delta = comparison_pass_rate - baseline_pass_rate

            # Calculate average score delta
            baseline_avg_score = baseline_summary.avg_overall_score
            comparison_avg_score = comparison_summary.avg_overall_score
            avg_score_delta = comparison_avg_score - baseline_avg_score

            # Load detailed results for statistical testing and flipped cases
            baseline_results = self.results_manager.get_results(
                run_id=baseline_run_id,
                category=None,
                passed=None,
                limit=10000,  # Get all results
                offset=0,
            )

            comparison_results = self.results_manager.get_results(
                run_id=comparison_run_id,
                category=None,
                passed=None,
                limit=10000,  # Get all results
                offset=0,
            )

            # Statistical significance for pass rate
            pass_rate_significant, pass_rate_p_value = self._calculate_pass_rate_significance(
                baseline_passed=baseline_summary.passed_count,
                baseline_total=baseline_summary.total_count,
                comparison_passed=comparison_summary.passed_count,
                comparison_total=comparison_summary.total_count,
            )

            # Statistical significance for scores
            baseline_scores = [r.overall_score for r in baseline_results]
            comparison_scores = [r.overall_score for r in comparison_results]

            score_significant, score_p_value = self._calculate_score_significance(
                baseline_scores=baseline_scores,
                comparison_scores=comparison_scores,
            )

            # Overall significance (either test is significant)
            is_significant = pass_rate_significant or score_significant
            p_value = min(pass_rate_p_value, score_p_value)

            # Find flipped cases
            passed_to_failed, failed_to_passed = self._find_flipped_cases(
                baseline_results=baseline_results,
                comparison_results=comparison_results,
            )

            # Calculate category deltas
            category_deltas = self._calculate_category_deltas(
                baseline_summary=baseline_summary,
                comparison_summary=comparison_summary,
            )

            logger.info(
                "comparison_completed",
                baseline_run_id=baseline_run_id,
                comparison_run_id=comparison_run_id,
                pass_rate_delta=pass_rate_delta,
                avg_score_delta=avg_score_delta,
                is_significant=is_significant,
                p_value=p_value,
            )

            return RunComparison(
                baseline_run_id=baseline_run_id,
                comparison_run_id=comparison_run_id,
                pass_rate_delta=pass_rate_delta,
                avg_score_delta=avg_score_delta,
                is_significant=is_significant,
                p_value=p_value,
                category_deltas=category_deltas,
                passed_to_failed=passed_to_failed,
                failed_to_passed=failed_to_passed,
            )

        except RunNotFoundError:
            # Re-raise run not found errors
            raise
        except Exception as e:
            msg = f"Comparison failed: {e}"
            logger.error(
                "comparison_failed",
                baseline_run_id=baseline_run_id,
                comparison_run_id=comparison_run_id,
                error=str(e),
                error_type=type(e).__name__,
            )
            raise ComparisonEngineError(msg) from e
