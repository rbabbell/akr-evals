"""Integration tests for REST API."""

from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from akr_evals.api.app import app
from akr_evals.core.schemas import CategoryStats, RunComparison, RunSummary

client = TestClient(app)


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
        },
        passed_to_failed=["dbg_003", "dbg_007"],
        failed_to_passed=["onb_004"],
    )


class TestHealthEndpoint:
    """Test health check endpoint."""

    def test_health_check(self):
        """Test health check returns 200 OK."""
        response = client.get("/health")
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "akr-evals-api"
        assert "version" in data


class TestRunsEndpoints:
    """Test runs-related endpoints."""

    @patch("akr_evals.api.routes.get_results_manager")
    def test_list_runs(self, mock_get_manager, sample_run_summary):
        """Test listing runs."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.list_runs.return_value = [sample_run_summary]
        mock_get_manager.return_value = mock_manager

        # Make request
        response = client.get("/api/v1/runs")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["run_id"] == "run_20241204_120000_abc123"
        assert data[0]["dataset_version"] == "v1"

    @patch("akr_evals.api.routes.get_results_manager")
    def test_list_runs_with_dataset_filter(self, mock_get_manager, sample_run_summary):
        """Test listing runs filtered by dataset."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.list_runs.return_value = [sample_run_summary]
        mock_get_manager.return_value = mock_manager

        # Make request
        response = client.get("/api/v1/runs?dataset=v1")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1

    @patch("akr_evals.api.routes.get_results_manager")
    def test_list_runs_with_limit(self, mock_get_manager, sample_run_summary):
        """Test listing runs with limit."""
        # Setup mock - create multiple runs
        runs = [sample_run_summary] * 30
        mock_manager = MagicMock()
        mock_manager.list_runs.return_value = runs
        mock_get_manager.return_value = mock_manager

        # Make request with limit
        response = client.get("/api/v1/runs?limit=10")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 10

    @patch("akr_evals.api.routes.get_results_manager")
    def test_get_run(self, mock_get_manager, sample_run_summary):
        """Test getting a specific run."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_run.return_value = sample_run_summary
        mock_get_manager.return_value = mock_manager

        # Make request
        response = client.get("/api/v1/runs/run_20241204_120000_abc123")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["run_id"] == "run_20241204_120000_abc123"
        assert data["total_count"] == 100
        assert data["passed_count"] == 85

    @patch("akr_evals.api.routes.get_results_manager")
    def test_get_run_not_found(self, mock_get_manager):
        """Test getting a run that doesn't exist."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_run.return_value = None
        mock_get_manager.return_value = mock_manager

        # Make request
        response = client.get("/api/v1/runs/nonexistent")

        # Assert
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    @patch("akr_evals.api.routes.get_results_manager")
    def test_get_run_results(self, mock_get_manager, sample_run_summary):
        """Test getting run results."""
        from akr_evals.core.schemas import AKRResponse, EvaluatorResult, TestResult

        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_run.return_value = sample_run_summary
        mock_manager.get_results.return_value = [
            TestResult(
                test_case_id="onb_001",
                run_id="run_20241204_120000_abc123",
                timestamp=datetime(2024, 12, 4, 12, 1, 0, tzinfo=UTC),
                akr_response=AKRResponse(
                    answer="Test answer",
                    route="doc",
                    confidence=0.95,
                    sources=["docs"],
                    latency_ms=100,
                ),
                evaluator_results=[
                    EvaluatorResult(
                        evaluator_name="test",
                        passed=True,
                        score=0.9,
                        details={},
                    )
                ],
                judge_score=None,
                passed=True,
                overall_score=0.9,
                judge_input_tokens=0,
                judge_output_tokens=0,
                judge_cost_usd=0.0,
            )
        ]
        mock_get_manager.return_value = mock_manager

        # Make request
        response = client.get("/api/v1/runs/run_20241204_120000_abc123/results")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["test_case_id"] == "onb_001"

    @patch("akr_evals.api.routes.get_results_manager")
    def test_get_run_results_with_filters(self, mock_get_manager, sample_run_summary):
        """Test getting run results with filters."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_run.return_value = sample_run_summary
        mock_manager.get_results.return_value = []
        mock_get_manager.return_value = mock_manager

        # Make request with filters
        response = client.get(
            "/api/v1/runs/run_20241204_120000_abc123/results"
            "?category=onboarding&passed=true&limit=50&offset=10"
        )

        # Assert
        assert response.status_code == 200
        # Verify filters were passed to manager
        mock_manager.get_results.assert_called_once()
        call_kwargs = mock_manager.get_results.call_args.kwargs
        assert call_kwargs["category"] == "onboarding"
        assert call_kwargs["passed"] is True
        assert call_kwargs["limit"] == 50
        assert call_kwargs["offset"] == 10

    @patch("akr_evals.api.routes.get_dataset_manager")
    @patch("akr_evals.api.routes.run_evaluation_background")
    def test_create_run(self, mock_run_bg, mock_get_dataset_manager):
        """Test creating a new run."""
        # Setup mocks
        mock_dataset_manager = MagicMock()
        mock_dataset = MagicMock()
        mock_dataset.test_cases = [MagicMock()] * 10
        mock_dataset_manager.load.return_value = mock_dataset
        mock_get_dataset_manager.return_value = mock_dataset_manager

        # Make request
        response = client.post(
            "/api/v1/runs",
            json={
                "dataset_version": "v1",
                "akr_url": "http://localhost:8000/query",
                "config_name": "default",
                "mock_mode": "good",
            },
        )

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert "run_id" in data
        assert data["status"] == "started"
        assert "background" in data["message"]

    @patch("akr_evals.api.routes.get_dataset_manager")
    def test_create_run_dataset_not_found(self, mock_get_dataset_manager):
        """Test creating a run with non-existent dataset."""
        from akr_evals.core.dataset import DatasetNotFoundError

        # Setup mock
        mock_dataset_manager = MagicMock()
        mock_dataset_manager.load.side_effect = DatasetNotFoundError("Dataset not found: v999")
        mock_get_dataset_manager.return_value = mock_dataset_manager

        # Make request
        response = client.post(
            "/api/v1/runs",
            json={"dataset_version": "v999"},
        )

        # Assert
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()


class TestCompareEndpoint:
    """Test comparison endpoint."""

    @patch("akr_evals.api.routes.get_comparison_engine")
    def test_compare_runs(self, mock_get_engine, sample_comparison):
        """Test comparing two runs."""
        # Setup mock
        mock_engine = MagicMock()
        mock_engine.compare.return_value = sample_comparison
        mock_get_engine.return_value = mock_engine

        # Make request
        response = client.post(
            "/api/v1/compare",
            json={
                "baseline_run_id": "run_baseline",
                "comparison_run_id": "run_comparison",
            },
        )

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["baseline_run_id"] == "run_baseline"
        assert data["comparison_run_id"] == "run_comparison"
        assert data["is_significant"] is True
        assert data["pass_rate_delta"] == -5.0

    @patch("akr_evals.api.routes.get_comparison_engine")
    def test_compare_runs_not_found(self, mock_get_engine):
        """Test comparing with non-existent run."""
        from akr_evals.core.results import RunNotFoundError

        # Setup mock
        mock_engine = MagicMock()
        mock_engine.compare.side_effect = RunNotFoundError("Run not found: run_fake")
        mock_get_engine.return_value = mock_engine

        # Make request
        response = client.post(
            "/api/v1/compare",
            json={
                "baseline_run_id": "run_fake",
                "comparison_run_id": "run_comparison",
            },
        )

        # Assert
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()


class TestDatasetsEndpoints:
    """Test datasets-related endpoints."""

    @patch("akr_evals.api.routes.get_dataset_manager")
    def test_list_datasets(self, mock_get_manager):
        """Test listing datasets."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.list_versions.return_value = ["v1", "v2", "v3"]
        mock_get_manager.return_value = mock_manager

        # Make request
        response = client.get("/api/v1/datasets")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3
        assert "v1" in data
        assert "v2" in data

    @patch("akr_evals.api.routes.get_dataset_manager")
    def test_get_dataset(self, mock_get_manager):
        """Test getting dataset info."""
        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_info.return_value = {
            "version": "v1",
            "created_at": "2024-12-04T12:00:00Z",
            "description": "Test dataset",
            "generator_model": "gpt-4o",
            "total_count": 100,
            "by_category": {"onboarding": 20, "debugging": 20},
            "by_difficulty": {"easy": 30, "medium": 40, "hard": 30},
        }
        mock_get_manager.return_value = mock_manager

        # Make request
        response = client.get("/api/v1/datasets/v1")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["version"] == "v1"
        assert data["total_count"] == 100

    @patch("akr_evals.api.routes.get_dataset_manager")
    def test_get_dataset_not_found(self, mock_get_manager):
        """Test getting non-existent dataset."""
        from akr_evals.core.dataset import DatasetNotFoundError

        # Setup mock
        mock_manager = MagicMock()
        mock_manager.get_info.side_effect = DatasetNotFoundError("Dataset not found: v999")
        mock_get_manager.return_value = mock_manager

        # Make request
        response = client.get("/api/v1/datasets/v999")

        # Assert
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()


class TestCORS:
    """Test CORS configuration."""

    def test_cors_headers_allowed_origin(self):
        """Test that CORS headers are present for allowed origins."""
        response = client.options(
            "/health",
            headers={"Origin": "http://localhost:3000"},
        )

        # CORS middleware should add headers for allowed origin
        assert "access-control-allow-origin" in response.headers
        assert response.headers["access-control-allow-origin"] == "http://localhost:3000"

    def test_cors_rejects_unauthorized_origin(self):
        """Test that CORS rejects requests from unauthorized origins."""
        response = client.options(
            "/health",
            headers={"Origin": "https://evil.com"},
        )

        # Should not include allow-origin header for unauthorized origin
        # Or should be 'null' or not match the origin
        if "access-control-allow-origin" in response.headers:
            # If header is present, it should NOT be the evil origin
            assert response.headers["access-control-allow-origin"] != "https://evil.com"

    def test_cors_allows_localhost_variants(self):
        """Test that CORS allows various localhost origins."""
        allowed_origins = [
            "http://localhost:3000",
            "http://localhost:8080",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:8080",
        ]

        for origin in allowed_origins:
            response = client.options(
                "/health",
                headers={"Origin": origin},
            )
            # Should allow these origins
            assert "access-control-allow-origin" in response.headers


class TestOpenAPI:
    """Test OpenAPI documentation."""

    def test_openapi_json(self):
        """Test OpenAPI schema is available."""
        response = client.get("/openapi.json")
        assert response.status_code == 200

        data = response.json()
        assert data["info"]["title"] == "AKR-Evals API"
        assert data["info"]["version"] == "0.1.0"
        assert "paths" in data

    def test_swagger_ui(self):
        """Test Swagger UI is available."""
        response = client.get("/docs")
        assert response.status_code == 200
        assert "swagger" in response.text.lower()

    def test_redoc(self):
        """Test ReDoc is available."""
        response = client.get("/redoc")
        assert response.status_code == 200
        assert "redoc" in response.text.lower()


class TestURLValidation:
    """Test URL validation / SSRF prevention."""

    @patch("akr_evals.api.routes.get_dataset_manager")
    def test_create_run_rejects_file_scheme(self, mock_get_dataset_manager):
        """Test API rejects file:// URLs (SSRF prevention)."""
        # Setup mock
        mock_dataset_manager = MagicMock()
        mock_dataset = MagicMock()
        mock_dataset.test_cases = [MagicMock()] * 10
        mock_dataset_manager.load.return_value = mock_dataset
        mock_get_dataset_manager.return_value = mock_dataset_manager

        # Make request with file:// URL
        response = client.post(
            "/api/v1/runs",
            json={
                "dataset_version": "v1",
                "akr_url": "file:///etc/passwd",
            },
        )

        # Should reject with 422 (Pydantic validation error)
        assert response.status_code == 422
        # Check that error mentions invalid scheme or validation
        detail_msg = str(response.json())
        assert "scheme" in detail_msg.lower() or "value_error" in detail_msg.lower()

    @patch("akr_evals.api.routes.get_dataset_manager")
    def test_create_run_rejects_ftp_scheme(self, mock_get_dataset_manager):
        """Test API rejects ftp:// URLs (SSRF prevention)."""
        # Setup mock
        mock_dataset_manager = MagicMock()
        mock_dataset = MagicMock()
        mock_dataset.test_cases = [MagicMock()] * 10
        mock_dataset_manager.load.return_value = mock_dataset
        mock_get_dataset_manager.return_value = mock_dataset_manager

        # Make request with ftp:// URL
        response = client.post(
            "/api/v1/runs",
            json={
                "dataset_version": "v1",
                "akr_url": "ftp://internal-server/data",
            },
        )

        # Should reject with 422
        assert response.status_code == 422

    @patch("akr_evals.api.routes.get_dataset_manager")
    def test_create_run_rejects_unauthorized_host(self, mock_get_dataset_manager):
        """Test API rejects URLs with unauthorized hosts (SSRF prevention)."""
        # Setup mock
        mock_dataset_manager = MagicMock()
        mock_dataset = MagicMock()
        mock_dataset.test_cases = [MagicMock()] * 10
        mock_dataset_manager.load.return_value = mock_dataset
        mock_get_dataset_manager.return_value = mock_dataset_manager

        # Make request with unauthorized host
        response = client.post(
            "/api/v1/runs",
            json={
                "dataset_version": "v1",
                "akr_url": "http://evil.com/query",
            },
        )

        # Should reject with 422
        assert response.status_code == 422
        detail_msg = str(response.json())
        assert "not allowed" in detail_msg.lower() or "host" in detail_msg.lower()

    @patch("akr_evals.api.routes.get_dataset_manager")
    def test_create_run_rejects_private_ip(self, mock_get_dataset_manager):
        """Test API rejects private IP addresses (SSRF prevention)."""
        # Setup mock
        mock_dataset_manager = MagicMock()
        mock_dataset = MagicMock()
        mock_dataset.test_cases = [MagicMock()] * 10
        mock_dataset_manager.load.return_value = mock_dataset
        mock_get_dataset_manager.return_value = mock_dataset_manager

        # Make request with private IP (not in allowlist)
        response = client.post(
            "/api/v1/runs",
            json={
                "dataset_version": "v1",
                "akr_url": "http://192.168.1.1:8000/query",
            },
        )

        # Should reject with 422
        assert response.status_code == 422
        detail_msg = str(response.json())
        assert "not allowed" in detail_msg.lower() or "host" in detail_msg.lower()

    @patch("akr_evals.api.routes.get_dataset_manager")
    def test_create_run_rejects_credentials_in_url(self, mock_get_dataset_manager):
        """Test API rejects URLs with credentials (security best practice)."""
        # Setup mock
        mock_dataset_manager = MagicMock()
        mock_dataset = MagicMock()
        mock_dataset.test_cases = [MagicMock()] * 10
        mock_dataset_manager.load.return_value = mock_dataset
        mock_get_dataset_manager.return_value = mock_dataset_manager

        # Make request with credentials in URL
        response = client.post(
            "/api/v1/runs",
            json={
                "dataset_version": "v1",
                "akr_url": "http://user:pass@localhost:8000/query",
            },
        )

        # Should reject with 422
        assert response.status_code == 422
        detail_msg = str(response.json())
        assert "credentials" in detail_msg.lower()

    @patch("akr_evals.api.routes.get_dataset_manager")
    def test_create_run_rejects_non_standard_port(self, mock_get_dataset_manager):
        """Test API rejects non-standard ports (port scanning prevention)."""
        # Setup mock
        mock_dataset_manager = MagicMock()
        mock_dataset = MagicMock()
        mock_dataset.test_cases = [MagicMock()] * 10
        mock_dataset_manager.load.return_value = mock_dataset
        mock_get_dataset_manager.return_value = mock_dataset_manager

        # Make request with non-standard port (e.g., Redis port)
        response = client.post(
            "/api/v1/runs",
            json={
                "dataset_version": "v1",
                "akr_url": "http://localhost:6379/query",
            },
        )

        # Should reject with 422
        assert response.status_code == 422
        detail_msg = str(response.json())
        assert "port" in detail_msg.lower()

    @patch("akr_evals.api.routes.get_dataset_manager")
    @patch("akr_evals.api.routes.run_evaluation_background")
    def test_create_run_accepts_valid_localhost_url(self, mock_run_bg, mock_get_dataset_manager):
        """Test API accepts valid localhost URLs."""
        # Setup mocks
        mock_dataset_manager = MagicMock()
        mock_dataset = MagicMock()
        mock_dataset.test_cases = [MagicMock()] * 10
        mock_dataset_manager.load.return_value = mock_dataset
        mock_get_dataset_manager.return_value = mock_dataset_manager

        # Make request with valid localhost URL
        response = client.post(
            "/api/v1/runs",
            json={
                "dataset_version": "v1",
                "akr_url": "http://localhost:8000/query",
            },
        )

        # Should accept with 200
        assert response.status_code == 200
        data = response.json()
        assert "run_id" in data
        assert data["status"] == "started"

    @patch("akr_evals.api.routes.get_dataset_manager")
    @patch("akr_evals.api.routes.run_evaluation_background")
    def test_create_run_accepts_127_0_0_1(self, mock_run_bg, mock_get_dataset_manager):
        """Test API accepts 127.0.0.1 URLs."""
        # Setup mocks
        mock_dataset_manager = MagicMock()
        mock_dataset = MagicMock()
        mock_dataset.test_cases = [MagicMock()] * 10
        mock_dataset_manager.load.return_value = mock_dataset
        mock_get_dataset_manager.return_value = mock_dataset_manager

        # Make request with 127.0.0.1 URL
        response = client.post(
            "/api/v1/runs",
            json={
                "dataset_version": "v1",
                "akr_url": "http://127.0.0.1:8000/query",
            },
        )

        # Should accept with 200
        assert response.status_code == 200
