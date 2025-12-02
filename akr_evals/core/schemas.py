"""Core Pydantic schemas for AKR-Evals."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, computed_field


class Category(str, Enum):
    """Test case category."""

    ONBOARDING = "onboarding"
    DEBUGGING = "debugging"
    ARCHITECTURE = "architecture"
    INCIDENTS = "incidents"
    POLICY = "policy"


class Difficulty(str, Enum):
    """Test case difficulty level."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class TestCase(BaseModel):
    """A single test case for AKR evaluation.

    Attributes:
        id: Unique identifier (format: category_###, e.g., 'onb_001')
        category: Question category
        query: User query to test
        expected_route: Expected routing decision (e.g., 'doc', 'search', 'expert')
        expected_entities: List of entities that should appear in response
        reference_answer: Gold standard answer for evaluation
        difficulty: Difficulty level of the test case
        metadata: Additional metadata (tags, notes, etc.)
    """

    id: str = Field(..., pattern=r"^[a-z]{3}_\d{3}$", description="Unique test case ID")
    category: Category = Field(..., description="Question category")
    query: str = Field(..., min_length=10, max_length=500, description="User query")
    expected_route: str = Field(..., description="Expected routing decision")
    expected_entities: list[str] = Field(
        default_factory=list, description="Expected entities in response"
    )
    reference_answer: str = Field(
        ..., min_length=50, max_length=2000, description="Reference answer for comparison"
    )
    difficulty: Difficulty = Field(..., description="Difficulty level")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    model_config = {"frozen": True}


class TestDataset(BaseModel):
    """Collection of test cases for evaluation.

    Attributes:
        version: Dataset version identifier (e.g., 'v1', 'v2')
        created_at: Timestamp when dataset was created
        description: Human-readable description of dataset
        generator_model: LLM model used to generate test cases (e.g., 'gpt-4o')
        test_cases: List of test cases in this dataset
    """

    version: str = Field(..., description="Dataset version")
    created_at: datetime = Field(..., description="Creation timestamp")
    description: str = Field(..., description="Dataset description")
    generator_model: str = Field(..., description="Model used for generation")
    test_cases: list[TestCase] = Field(..., description="Test cases in dataset")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def by_category(self) -> dict[Category, list[TestCase]]:
        """Group test cases by category."""
        result: dict[Category, list[TestCase]] = {cat: [] for cat in Category}
        for test_case in self.test_cases:
            result[test_case.category].append(test_case)
        return result

    def __len__(self) -> int:
        """Return number of test cases."""
        return len(self.test_cases)


class AKRResponse(BaseModel):
    """Response from AKR system (mock or real).

    Attributes:
        answer: The response text from AKR
        route: Routing decision (e.g., 'doc', 'search', 'expert')
        confidence: Confidence score for the routing decision (0.0-1.0)
        sources: List of sources used to generate the answer
        latency_ms: Response time in milliseconds
    """

    answer: str = Field(..., description="Response text")
    route: str = Field(..., description="Routing decision")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score")
    sources: list[str] = Field(default_factory=list, description="Sources used")
    latency_ms: int = Field(..., ge=0, description="Response latency in ms")


class JudgeScore(BaseModel):
    """LLM Judge evaluation scores.

    Attributes:
        accuracy_score: Factual correctness (0.0-1.0 continuous scale)
        completeness_score: Coverage of all aspects (0.0-1.0 continuous scale)
        helpfulness_score: Clarity and actionability (0.0-1.0 continuous scale)
        accuracy_reasoning: Specific reasoning for accuracy score
        completeness_reasoning: Specific reasoning for completeness score
        helpfulness_reasoning: Specific reasoning for helpfulness score
        factual_errors: List of specific factual errors found (empty if none)
        missing_aspects: List of missing aspects that should be included (empty if none)
    """

    accuracy_score: float = Field(..., ge=0.0, le=1.0, description="Accuracy score (0.0-1.0)")
    completeness_score: float = Field(
        ..., ge=0.0, le=1.0, description="Completeness score (0.0-1.0)"
    )
    helpfulness_score: float = Field(..., ge=0.0, le=1.0, description="Helpfulness score (0.0-1.0)")
    accuracy_reasoning: str = Field(..., description="Reasoning for accuracy score")
    completeness_reasoning: str = Field(..., description="Reasoning for completeness score")
    helpfulness_reasoning: str = Field(..., description="Reasoning for helpfulness score")
    factual_errors: list[str] = Field(
        default_factory=list, description="Specific factual errors found"
    )
    missing_aspects: list[str] = Field(
        default_factory=list, description="Missing aspects that should be included"
    )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def average(self) -> float:
        """Calculate average score across all dimensions."""
        return (self.accuracy_score + self.completeness_score + self.helpfulness_score) / 3.0

    def passed(
        self,
        min_accuracy: float = 0.7,
        min_completeness: float = 0.7,
        min_helpfulness: float = 0.7,
    ) -> bool:
        """Check if scores meet minimum thresholds.

        Args:
            min_accuracy: Minimum accuracy score required (default: 0.7)
            min_completeness: Minimum completeness score required (default: 0.7)
            min_helpfulness: Minimum helpfulness score required (default: 0.7)

        Returns:
            True if all scores meet their respective minimums
        """
        return (
            self.accuracy_score >= min_accuracy
            and self.completeness_score >= min_completeness
            and self.helpfulness_score >= min_helpfulness
        )


class EvaluatorResult(BaseModel):
    """Result from a single evaluator.

    Attributes:
        evaluator_name: Name of the evaluator (e.g., 'route', 'entity', 'llm_judge')
        passed: Whether this evaluator passed
        score: Numeric score (0.0-1.0)
        details: Additional details (expected/actual values, etc.)
    """

    evaluator_name: str = Field(..., description="Evaluator name")
    passed: bool = Field(..., description="Pass/fail status")
    score: float = Field(..., ge=0.0, le=1.0, description="Score (0.0-1.0)")
    details: dict[str, Any] = Field(default_factory=dict, description="Additional details")


class TestResult(BaseModel):
    """Complete result for one test case evaluation.

    Attributes:
        test_case_id: ID of the test case
        run_id: ID of the evaluation run
        timestamp: When evaluation occurred
        akr_response: Response from AKR
        evaluator_results: Results from all evaluators
        judge_score: Score from LLM Judge (if applicable)
        passed: Overall pass/fail status
        overall_score: Overall numeric score
        judge_input_tokens: Token count for judge input
        judge_output_tokens: Token count for judge output
        judge_cost_usd: Cost of judge evaluation in USD
    """

    test_case_id: str = Field(..., description="Test case ID")
    run_id: str = Field(..., description="Evaluation run ID")
    timestamp: datetime = Field(..., description="Evaluation timestamp")
    akr_response: AKRResponse = Field(..., description="AKR response")
    evaluator_results: list[EvaluatorResult] = Field(..., description="Results from evaluators")
    judge_score: JudgeScore | None = Field(default=None, description="LLM Judge score")
    passed: bool = Field(..., description="Overall pass status")
    overall_score: float = Field(..., description="Overall score")
    judge_input_tokens: int = Field(default=0, ge=0, description="Judge input tokens")
    judge_output_tokens: int = Field(default=0, ge=0, description="Judge output tokens")
    judge_cost_usd: float = Field(default=0.0, ge=0.0, description="Judge cost in USD")


class CategoryStats(BaseModel):
    """Statistics for a single category.

    Attributes:
        total: Total number of test cases
        passed: Number passed
        failed: Number failed
        avg_score: Average score
    """

    total: int = Field(..., ge=0, description="Total test cases")
    passed: int = Field(..., ge=0, description="Passed count")
    failed: int = Field(..., ge=0, description="Failed count")
    avg_score: float = Field(..., ge=0.0, description="Average score")


class RunSummary(BaseModel):
    """Summary of an evaluation run.

    Attributes:
        run_id: Unique run identifier
        dataset_version: Version of test dataset used
        config_name: Configuration name
        mock_mode: Mock AKR mode (good/degraded/broken)
        started_at: Run start time
        completed_at: Run completion time (None if still running)
        total_count: Total test cases
        passed_count: Number passed
        failed_count: Number failed
        error_count: Number with errors
        avg_accuracy: Average accuracy score
        avg_completeness: Average completeness score
        avg_helpfulness: Average helpfulness score
        avg_overall_score: Average overall score
        by_category: Stats broken down by category
        total_cost_usd: Total cost in USD
    """

    run_id: str = Field(..., description="Run ID")
    dataset_version: str = Field(..., description="Dataset version")
    config_name: str = Field(..., description="Config name")
    mock_mode: str = Field(..., description="Mock mode")
    started_at: datetime = Field(..., description="Start time")
    completed_at: datetime | None = Field(default=None, description="Completion time")
    total_count: int = Field(..., ge=0, description="Total test cases")
    passed_count: int = Field(..., ge=0, description="Passed count")
    failed_count: int = Field(..., ge=0, description="Failed count")
    error_count: int = Field(default=0, ge=0, description="Error count")
    avg_accuracy: float = Field(..., ge=0.0, description="Avg accuracy")
    avg_completeness: float = Field(..., ge=0.0, description="Avg completeness")
    avg_helpfulness: float = Field(..., ge=0.0, description="Avg helpfulness")
    avg_overall_score: float = Field(..., ge=0.0, description="Avg overall score")
    by_category: dict[str, CategoryStats] = Field(..., description="Stats by category")
    total_cost_usd: float = Field(default=0.0, ge=0.0, description="Total cost USD")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def pass_rate(self) -> float:
        """Calculate pass rate as percentage."""
        if self.total_count == 0:
            return 0.0
        return (self.passed_count / self.total_count) * 100.0


class RunComparison(BaseModel):
    """Comparison between two evaluation runs.

    Attributes:
        baseline_run_id: Baseline run ID
        comparison_run_id: Comparison run ID
        pass_rate_delta: Change in pass rate (percentage points)
        avg_score_delta: Change in average score
        is_significant: Whether difference is statistically significant
        p_value: P-value from statistical test (if applicable)
        category_deltas: Score deltas per category
        passed_to_failed: Test case IDs that went from pass to fail
        failed_to_passed: Test case IDs that went from fail to pass
    """

    baseline_run_id: str = Field(..., description="Baseline run ID")
    comparison_run_id: str = Field(..., description="Comparison run ID")
    pass_rate_delta: float = Field(..., description="Pass rate change")
    avg_score_delta: float = Field(..., description="Avg score change")
    is_significant: bool = Field(..., description="Statistical significance")
    p_value: float | None = Field(default=None, description="P-value")
    category_deltas: dict[str, float] = Field(..., description="Category deltas")
    passed_to_failed: list[str] = Field(default_factory=list, description="IDs passed→failed")
    failed_to_passed: list[str] = Field(default_factory=list, description="IDs failed→passed")
