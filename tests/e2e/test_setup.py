"""Smoke tests to verify E2E test setup and fixtures."""

import httpx
import pytest
from pathlib import Path

from akr_evals.core.results import ResultsManager
from akr_evals.core.dataset import DatasetManager


@pytest.mark.asyncio
@pytest.mark.skip(reason="Server fixture has async/uvicorn interaction issues - will test via full pipeline")
async def test_mock_akr_server_fixture(mock_akr_server: str) -> None:
    """Verify mock AKR server fixture starts successfully.

    Note: This test is skipped due to uvicorn/async event loop conflicts.
    Server functionality is tested via full pipeline tests instead.
    """
    assert mock_akr_server == "http://127.0.0.1:8899"

    # Test health endpoint with explicit timeout
    async with httpx.AsyncClient(timeout=5.0) as client:
        response = await client.get(f"{mock_akr_server}/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_temp_test_dataset_fixture(temp_test_dataset: tuple[str, Path]) -> None:
    """Verify temp test dataset fixture creates valid dataset."""
    dataset_version, dataset_root = temp_test_dataset

    assert dataset_version == "e2e_test"
    assert dataset_root.exists()
    assert dataset_root.is_dir()

    # Verify dataset structure
    dataset_dir = dataset_root / dataset_version
    assert dataset_dir.exists()

    # Check metadata.json
    metadata_file = dataset_dir / "metadata.json"
    assert metadata_file.exists()

    # Check category files
    categories = ["onboarding", "debugging", "architecture", "incidents", "policy"]
    for category in categories:
        category_file = dataset_dir / f"{category}.json"
        assert category_file.exists()

    # Load dataset and verify
    manager = DatasetManager(data_dir=dataset_root)
    dataset = manager.load(dataset_version)

    assert dataset.version == dataset_version
    assert len(dataset.test_cases) == 10
    assert dataset.generator_model == "e2e_test_fixture"


def test_temp_db_fixture(temp_db: Path) -> None:
    """Verify temp database fixture provides valid path."""
    assert temp_db.name == "e2e_test.duckdb"
    assert temp_db.parent.exists()

    # Verify ResultsManager can initialize with temp DB
    manager = ResultsManager(db_path=temp_db)
    assert manager is not None


def test_results_manager_fixture(results_manager: ResultsManager) -> None:
    """Verify results manager fixture works."""
    assert results_manager is not None

    # Test basic operation
    runs = results_manager.list_runs()
    assert runs is not None
    assert isinstance(runs, list)
    assert len(runs) == 0  # No runs yet
