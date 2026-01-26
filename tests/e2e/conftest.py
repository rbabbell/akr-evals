"""Shared fixtures for E2E integration tests."""

import asyncio
import json
import tempfile
import time
from pathlib import Path
from typing import Generator

import httpx
import pytest
import uvicorn

from akr_evals.core.config import DatabaseConfig, EvaluationConfig, Settings
from akr_evals.core.results import ResultsManager
from akr_evals.core.schemas import Category, Difficulty, TestCase, TestDataset


@pytest.fixture(scope="module")
def event_loop():
    """Create event loop for module-scoped async fixtures."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="module")
async def mock_akr_server() -> Generator[str, None, None]:
    """Start mock AKR server for E2E tests.

    Yields:
        URL of the mock AKR server (http://127.0.0.1:8899)

    Note:
        Server runs on port 8899 to avoid conflicts with development server (8080).
        Module-scoped to share server across all tests in a module.
    """
    from akr_evals.mock_akr.server import app

    # Configure server
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=8899,
        log_level="error",  # Suppress logs during tests
    )
    server = uvicorn.Server(config)

    # Start server in background
    task = asyncio.create_task(server.serve())

    # Give server time to initialize
    await asyncio.sleep(3.0)

    # Wait for server to be ready (polls until fast responses)
    server_url = "http://127.0.0.1:8899"
    await _wait_for_server(server_url, timeout=30.0)

    yield server_url

    # Shutdown server
    server.should_exit = True
    await task


async def _wait_for_server(url: str, timeout: float = 30.0) -> None:
    """Wait for server to be ready by polling health endpoint.

    Args:
        url: Base URL of the server
        timeout: Maximum time to wait in seconds

    Raises:
        TimeoutError: If server doesn't become ready within timeout

    Note:
        Performs multiple successful health checks to ensure server is truly ready.
        This helps avoid issues where first requests are slow.
    """
    start_time = time.time()
    successful_checks = 0
    required_checks = 3  # Need 3 successful fast responses

    async with httpx.AsyncClient(timeout=5.0) as client:
        while time.time() - start_time < timeout:
            try:
                check_start = time.time()
                response = await client.get(f"{url}/health")
                check_duration = time.time() - check_start

                if response.status_code == 200 and check_duration < 1.0:
                    successful_checks += 1
                    if successful_checks >= required_checks:
                        return  # Server is ready
                else:
                    successful_checks = 0  # Reset if slow response

            except (httpx.ConnectError, httpx.TimeoutException, httpx.ReadTimeout):
                successful_checks = 0  # Reset on error

            await asyncio.sleep(0.5)

    raise TimeoutError(f"Server at {url} did not become ready within {timeout}s")


@pytest.fixture
def temp_test_dataset(tmp_path: Path) -> tuple[str, Path]:
    """Create minimal E2E test dataset with 10 test cases (2 per category).

    Args:
        tmp_path: Pytest temporary directory

    Returns:
        Tuple of (dataset_version, dataset_root_path)
        - dataset_version: "e2e_test"
        - dataset_root_path: Path to test_cases directory

    Note:
        Creates dataset in tmp_path/test_cases/e2e_test/
        Dataset is automatically cleaned up after test completes.
    """
    dataset_version = "e2e_test"
    dataset_root = tmp_path / "test_cases"
    dataset_dir = dataset_root / dataset_version
    dataset_dir.mkdir(parents=True)

    # Create 2 test cases per category (10 total)
    categories = [
        (Category.ONBOARDING, "onboarding"),
        (Category.DEBUGGING, "debugging"),
        (Category.ARCHITECTURE, "architecture"),
        (Category.INCIDENTS, "incidents"),
        (Category.POLICY, "policy"),
    ]

    all_cases = []

    for category_enum, category_str in categories:
        cases = []
        for i in range(2):
            case_id = f"{category_str[:3]}_{i:03d}"
            test_case = TestCase(
                id=case_id,
                category=category_enum,
                query=f"Test query for {category_str} category #{i}. What should I know?",
                expected_route="doc",  # Most common route for simplicity
                expected_entities=[category_str, "test", "question"],
                reference_answer=f"This is a reference answer for {category_str} #{i}. "
                                f"It provides detailed information about the topic and helps "
                                f"evaluators assess the quality of the AKR response.",
                difficulty=Difficulty.MEDIUM,
                metadata={"test_type": "e2e", "category": category_str},
            )
            cases.append(test_case)
            all_cases.append(test_case)

        # Write category file
        category_file = dataset_dir / f"{category_str}.json"
        category_file.write_text(
            json.dumps([case.model_dump() for case in cases], indent=2)
        )

    # Create metadata.json
    metadata = {
        "version": dataset_version,
        "created_at": "2025-01-01T00:00:00Z",
        "description": "Minimal E2E test dataset with 10 test cases",
        "generator_model": "e2e_test_fixture",
        "total_count": 10,
        "categories": {
            category_str: 2 for _, category_str in categories
        },
    }
    metadata_file = dataset_dir / "metadata.json"
    metadata_file.write_text(json.dumps(metadata, indent=2))

    return dataset_version, dataset_root


@pytest.fixture
def temp_db(tmp_path: Path) -> Generator[Path, None, None]:
    """Create temporary DuckDB database for E2E tests.

    Args:
        tmp_path: Pytest temporary directory

    Yields:
        Path to temporary database file

    Note:
        Database is automatically cleaned up after test completes.
        Each test gets its own isolated database.
    """
    db_path = tmp_path / "e2e_test.duckdb"
    yield db_path
    # Cleanup handled by tmp_path fixture


@pytest.fixture
def e2e_config(temp_db: Path, mock_akr_server: str) -> Settings:
    """Create E2E test configuration with temporary database and mock server URL.

    Args:
        temp_db: Path to temporary database
        mock_akr_server: URL of mock AKR server

    Returns:
        Settings instance configured for E2E testing

    Note:
        Uses default evaluation settings but with temp DB and localhost AKR URL.
    """
    return Settings(
        database=DatabaseConfig(path=str(temp_db)),
        evaluation=EvaluationConfig(
            judge_model="gpt-4o",
            temperature=0.0,
            concurrency=5,  # Lower concurrency for E2E tests
            timeout_seconds=30,
        ),
    )


@pytest.fixture
def results_manager(temp_db: Path) -> ResultsManager:
    """Create ResultsManager instance with temporary database.

    Args:
        temp_db: Path to temporary database

    Returns:
        ResultsManager instance for storing/retrieving results

    Note:
        Uses temporary database that's cleaned up after test.
    """
    return ResultsManager(db_path=temp_db)
