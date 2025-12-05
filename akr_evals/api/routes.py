"""API routes for AKR-Evals."""

import os
from typing import Annotated
from urllib.parse import urlparse

import structlog
from fastapi import APIRouter, BackgroundTasks, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from akr_evals.core.comparison import ComparisonEngine
from akr_evals.core.config import load_config
from akr_evals.core.dataset import DatasetManager, DatasetNotFoundError
from akr_evals.core.results import ResultsManager, RunNotFoundError
from akr_evals.core.runner import EvalRunner
from akr_evals.core.schemas import RunComparison, RunSummary, TestResult

logger = structlog.get_logger()

router = APIRouter()

# Global managers (initialized once)
_results_manager = None
_dataset_manager = None
_comparison_engine = None

# SECURITY: Get allowed AKR hosts from environment variable
# Development default allows localhost
# Production should set: export ALLOWED_AKR_HOSTS="akr.company.com,akr-prod.company.com"
akr_hosts_str = os.getenv("ALLOWED_AKR_HOSTS", "localhost,127.0.0.1")
ALLOWED_AKR_HOSTS = [host.strip() for host in akr_hosts_str.split(",") if host.strip()]

logger.info("akr_url_validation", allowed_hosts=ALLOWED_AKR_HOSTS)


def get_results_manager() -> ResultsManager:
    """Get or create ResultsManager singleton."""
    global _results_manager
    if _results_manager is None:
        _results_manager = ResultsManager()
    return _results_manager


def get_dataset_manager() -> DatasetManager:
    """Get or create DatasetManager singleton."""
    global _dataset_manager
    if _dataset_manager is None:
        _dataset_manager = DatasetManager()
    return _dataset_manager


def get_comparison_engine() -> ComparisonEngine:
    """Get or create ComparisonEngine singleton."""
    global _comparison_engine
    if _comparison_engine is None:
        _comparison_engine = ComparisonEngine()
    return _comparison_engine


# Request/Response models
class RunRequest(BaseModel):
    """Request to start a new evaluation run."""

    dataset_version: str = Field(..., description="Dataset version to evaluate (e.g., 'v1')")
    akr_url: str = Field(
        default="http://localhost:8000/query",
        description="AKR endpoint URL",
    )
    config_name: str = Field(default="default", description="Configuration name")
    mock_mode: str = Field(default="good", description="Mock AKR mode (good/degraded/broken)")

    @field_validator("akr_url")
    @classmethod
    def validate_akr_url(cls, v: str) -> str:
        """Validate AKR URL to prevent SSRF attacks.

        Args:
            v: URL to validate

        Returns:
            Validated URL

        Raises:
            ValueError: If URL is not allowed
        """
        # Parse URL
        try:
            parsed = urlparse(v)
        except Exception as e:
            raise ValueError(f"Invalid URL format: {e}") from e

        # SECURITY: Only allow HTTP/HTTPS (prevent file://, ftp://, etc.)
        if parsed.scheme not in ("http", "https"):
            msg = f"Invalid URL scheme: {parsed.scheme}. Only http/https are allowed."
            raise ValueError(msg)

        # SECURITY: Check hostname is in allowlist
        if parsed.hostname not in ALLOWED_AKR_HOSTS:
            msg = (
                f"Host not allowed: {parsed.hostname}. "
                f"Allowed hosts: {', '.join(ALLOWED_AKR_HOSTS)}. "
                "Contact administrator to allowlist additional hosts."
            )
            raise ValueError(msg)

        # SECURITY: Prevent credentials in URL
        if parsed.username or parsed.password:
            raise ValueError("URL must not contain credentials (username/password)")

        # SECURITY: Restrict to standard ports to prevent port scanning
        # Allow common HTTP/HTTPS ports and development ports
        if parsed.port and parsed.port not in (80, 443, 8000, 8080, 8443):
            msg = (
                f"Non-standard port not allowed: {parsed.port}. "
                "Allowed ports: 80, 443, 8000, 8080, 8443"
            )
            raise ValueError(msg)

        return v


class RunResponse(BaseModel):
    """Response for run creation."""

    run_id: str = Field(..., description="Unique run identifier")
    status: str = Field(..., description="Run status (started/running/completed/failed)")
    message: str = Field(..., description="Status message")


class CompareRequest(BaseModel):
    """Request to compare two runs."""

    baseline_run_id: str = Field(..., description="Baseline run ID")
    comparison_run_id: str = Field(..., description="Comparison run ID")


class DatasetInfo(BaseModel):
    """Dataset information."""

    version: str
    created_at: str
    description: str
    generator_model: str
    total_count: int
    by_category: dict[str, int]
    by_difficulty: dict[str, int]


# Background task for running evaluations
async def run_evaluation_background(
    dataset_version: str,
    akr_url: str,
    config_name: str,
    mock_mode: str,
) -> None:
    """Run evaluation as a background task."""
    try:
        logger.info(
            "background_evaluation_started",
            dataset_version=dataset_version,
            akr_url=akr_url,
            mock_mode=mock_mode,
        )

        # Load config
        config = load_config()

        # Create EvalRunner
        runner = EvalRunner(akr_url=akr_url, config=config)

        # Run evaluation
        summary = await runner.run(
            dataset_version=dataset_version,
            config_name=config_name,
            mock_mode=mock_mode,
        )

        logger.info(
            "background_evaluation_completed",
            run_id=summary.run_id,
            pass_rate=summary.pass_rate,
            total_count=summary.total_count,
        )

    except Exception as e:
        logger.error(
            "background_evaluation_failed",
            dataset_version=dataset_version,
            error=str(e),
            error_type=type(e).__name__,
        )


# Routes


@router.post("/runs", response_model=RunResponse, tags=["Runs"])
async def create_run(request: RunRequest, background_tasks: BackgroundTasks):  # noqa: ANN201
    """Start a new evaluation run.

    This endpoint starts an evaluation run as a background task and returns immediately.
    Use GET /runs/{run_id} to check the status and results.
    """
    try:
        # Validate dataset exists
        dataset_manager = get_dataset_manager()
        try:
            dataset_manager.load(request.dataset_version)
        except DatasetNotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

        # Generate run ID (similar to EvalRunner)
        import uuid
        from datetime import UTC, datetime

        run_id = f"run_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"

        # Start evaluation in background
        background_tasks.add_task(
            run_evaluation_background,
            dataset_version=request.dataset_version,
            akr_url=request.akr_url,
            config_name=request.config_name,
            mock_mode=request.mock_mode,
        )

        logger.info(
            "run_created",
            run_id=run_id,
            dataset_version=request.dataset_version,
            akr_url=request.akr_url,
        )

        return RunResponse(
            run_id=run_id,
            status="started",
            message=f"Evaluation run {run_id} started in background",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("run_creation_failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to create run: {str(e)}") from e


@router.get("/runs", response_model=list[RunSummary], tags=["Runs"])
async def list_runs(  # noqa: ANN201
    dataset: Annotated[str | None, Query(description="Filter by dataset version")] = None,
    limit: Annotated[int, Query(description="Maximum number of runs to return", ge=1, le=100)] = 20,
):
    """List recent evaluation runs.

    Returns a list of run summaries, optionally filtered by dataset version.
    """
    try:
        manager = get_results_manager()
        all_runs = manager.list_runs()

        # Filter by dataset if requested
        runs = [r for r in all_runs if r.dataset_version == dataset] if dataset else all_runs

        # Apply limit
        runs = runs[:limit]

        logger.info("runs_listed", count=len(runs), dataset_filter=dataset)
        return runs

    except Exception as e:
        logger.error("list_runs_failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to list runs: {str(e)}") from e


@router.get("/runs/{run_id}", response_model=RunSummary, tags=["Runs"])
async def get_run(run_id: str):  # noqa: ANN201
    """Get run summary by ID.

    Returns detailed information about a specific evaluation run.
    """
    try:
        manager = get_results_manager()
        summary = manager.get_run(run_id)

        if summary is None:
            raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")

        logger.info("run_retrieved", run_id=run_id)
        return summary

    except HTTPException:
        raise
    except RunNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        logger.error("get_run_failed", run_id=run_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get run: {str(e)}") from e


@router.get("/runs/{run_id}/results", response_model=list[TestResult], tags=["Runs"])
async def get_run_results(  # noqa: ANN201
    run_id: str,
    category: Annotated[str | None, Query(description="Filter by category")] = None,
    passed: Annotated[bool | None, Query(description="Filter by pass/fail status")] = None,
    limit: Annotated[
        int, Query(description="Maximum number of results to return", ge=1, le=1000)
    ] = 100,
    offset: Annotated[int, Query(description="Number of results to skip", ge=0)] = 0,
):
    """Get detailed results for a run with pagination.

    Returns individual test results for the specified run, with optional filtering
    by category and pass/fail status.
    """
    try:
        manager = get_results_manager()

        # Verify run exists
        summary = manager.get_run(run_id)
        if summary is None:
            raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")

        # Get results
        results = manager.get_results(
            run_id=run_id,
            category=category,
            passed=passed,
            limit=limit,
            offset=offset,
        )

        logger.info(
            "run_results_retrieved",
            run_id=run_id,
            count=len(results),
            category=category,
            passed=passed,
        )
        return results

    except HTTPException:
        raise
    except Exception as e:
        logger.error("get_run_results_failed", run_id=run_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get results: {str(e)}") from e


@router.post("/compare", response_model=RunComparison, tags=["Comparison"])
async def compare_runs(request: CompareRequest):  # noqa: ANN201
    """Compare two evaluation runs.

    Performs statistical comparison between a baseline and comparison run,
    including significance testing and flipped case detection.
    """
    try:
        engine = get_comparison_engine()
        comparison = engine.compare(
            baseline_run_id=request.baseline_run_id,
            comparison_run_id=request.comparison_run_id,
        )

        logger.info(
            "runs_compared",
            baseline_run_id=request.baseline_run_id,
            comparison_run_id=request.comparison_run_id,
            is_significant=comparison.is_significant,
            pass_rate_delta=comparison.pass_rate_delta,
        )
        return comparison

    except RunNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        logger.error("compare_runs_failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to compare runs: {str(e)}") from e


@router.get("/datasets", response_model=list[str], tags=["Datasets"])
async def list_datasets():  # noqa: ANN201
    """List available dataset versions.

    Returns a list of all available dataset versions.
    """
    try:
        manager = get_dataset_manager()
        versions = manager.list_versions()

        logger.info("datasets_listed", count=len(versions))
        return versions

    except Exception as e:
        logger.error("list_datasets_failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to list datasets: {str(e)}") from e


@router.get("/datasets/{version}", response_model=DatasetInfo, tags=["Datasets"])
async def get_dataset(version: str):  # noqa: ANN201
    """Get dataset information.

    Returns detailed information about a specific dataset version.
    """
    try:
        manager = get_dataset_manager()
        info = manager.get_info(version)

        logger.info("dataset_retrieved", version=version)
        return DatasetInfo(**info)

    except DatasetNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        logger.error("get_dataset_failed", version=version, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get dataset: {str(e)}") from e
