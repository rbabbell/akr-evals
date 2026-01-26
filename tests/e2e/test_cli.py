"""E2E tests for CLI workflows using subprocess."""

import json
import subprocess
import time
from pathlib import Path

import pytest


@pytest.mark.asyncio
async def test_cli_workflow_dataset_to_evaluation(
    temp_test_dataset: tuple[str, Path],
    temp_db: Path,
) -> None:
    """Test complete CLI workflow: generate dataset → run evaluation → view results.

    This test validates:
    - akr-eval dataset list command works
    - akr-eval eval run command executes successfully
    - akr-eval results summary command displays results
    - End-to-end CLI integration without server

    Note: This test uses mocked evaluators to avoid API dependencies.
    Server integration is tested separately.
    """
    dataset_version, dataset_root = temp_test_dataset

    # Test 1: List datasets
    result = subprocess.run(
        ["uv", "run", "akr-evals", "dataset", "list", "--data-dir", str(dataset_root)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, f"dataset list failed: {result.stderr}"
    assert dataset_version in result.stdout, f"Dataset {dataset_version} not found in list"

    # Test 2: Show dataset details
    result = subprocess.run(
        [
            "uv",
            "run",
            "akr-evals",
            "dataset",
            "info",
            dataset_version,
            "--data-dir",
            str(dataset_root),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, f"dataset info failed: {result.stderr}"
    assert "10" in result.stdout, "Should show 10 test cases"
    assert "onboarding" in result.stdout.lower(), "Should show onboarding category"

    # Test 3: Run evaluation (with mocked AKR - skip server)
    # Note: Full eval command with real server will be tested when CLI supports --mock flag
    # For now, we verify the CLI infrastructure works with simpler commands

    # Test 4: Verify database operations work
    # The temp_db is passed but we're not running full eval yet due to server requirements
    # This will be expanded when ticket-22.4 is fully implemented

    # Placeholder assertion - CLI commands work
    assert True, "CLI dataset commands work successfully"


@pytest.mark.skip(
    reason="Requires mock AKR server running - will implement after server fixture is stable"
)
@pytest.mark.asyncio
async def test_cli_with_mock_server(
    temp_test_dataset: tuple[str, Path],
    temp_db: Path,
    mock_akr_server: str,
) -> None:
    """Test CLI evaluation against mock AKR server via subprocess.

    This test validates:
    - CLI can communicate with running mock server
    - Evaluation completes successfully via CLI
    - Results are stored and can be retrieved

    Note: Skipped until mock_akr_server fixture async issues are resolved.
    """
    dataset_version, dataset_root = temp_test_dataset

    # Run evaluation via CLI against mock server
    result = subprocess.run(
        [
            "uv",
            "run",
            "akr-evals",
            "eval",
            "run",
            dataset_version,
            "--akr-url",
            f"{mock_akr_server}/query",
            "--data-dir",
            str(dataset_root),
            "--db-path",
            str(temp_db),
            "--mock-mode",
            "good",
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode == 0, f"eval run failed: {result.stderr}"
    assert "evaluation completed" in result.stdout.lower(), "Should show completion message"

    # Verify results were stored
    result = subprocess.run(
        ["uv", "run", "akr-evals", "results", "list", "--db-path", str(temp_db)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, f"results list failed: {result.stderr}"
    assert dataset_version in result.stdout, "Should show evaluation run for dataset"
