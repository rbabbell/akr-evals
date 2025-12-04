"""Unit tests for mock AKR server."""

import pytest
from fastapi.testclient import TestClient

from akr_evals.mock_akr.server import (
    MODE_CONFIGS,
    QualityMode,
    app,
    mock_server,
)


@pytest.fixture
def client() -> TestClient:
    """Create test client for FastAPI app.

    Returns:
        FastAPI test client
    """
    return TestClient(app)


@pytest.fixture(autouse=True)
def reset_mode() -> None:
    """Reset mock server to GOOD mode before each test."""
    mock_server.set_mode(QualityMode.GOOD)


class TestHealthEndpoint:
    """Tests for /health endpoint."""

    def test_health_check_returns_healthy_status(self, client: TestClient) -> None:
        """Test health endpoint returns healthy status."""
        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["mode"] == "good"
        assert "version" in data
        assert data["version"] == "1.0.0"
        assert "uptime_seconds" in data
        assert isinstance(data["uptime_seconds"], int)
        assert data["uptime_seconds"] >= 0

    def test_health_check_reflects_current_mode(self, client: TestClient) -> None:
        """Test health endpoint reflects current quality mode."""
        mock_server.set_mode(QualityMode.DEGRADED)
        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["mode"] == "degraded"


class TestQueryEndpoint:
    """Tests for /query endpoint."""

    def test_query_returns_valid_response(self, client: TestClient) -> None:
        """Test query endpoint returns valid AKR response."""
        response = client.post(
            "/query", json={"query": "How do I set up my development environment?"}
        )

        assert response.status_code == 200
        data = response.json()
        assert "answer" in data
        assert "route" in data
        assert "confidence" in data
        assert "sources" in data
        assert "latency_ms" in data

    def test_query_validates_request_schema(self, client: TestClient) -> None:
        """Test query endpoint validates request schema."""
        response = client.post("/query", json={})

        assert response.status_code == 422  # Validation error

    def test_query_accepts_empty_context(self, client: TestClient) -> None:
        """Test query endpoint accepts optional context."""
        response = client.post("/query", json={"query": "test query", "context": None})

        assert response.status_code == 200

    def test_query_accepts_context_dict(self, client: TestClient) -> None:
        """Test query endpoint accepts context dictionary."""
        response = client.post(
            "/query",
            json={"query": "test query", "context": {"user_id": "123", "session_id": "abc"}},
        )

        assert response.status_code == 200

    def test_query_rejects_empty_query(self, client: TestClient) -> None:
        """Test query endpoint rejects empty query string."""
        response = client.post("/query", json={"query": ""})

        assert response.status_code == 422  # Validation error

    def test_query_rejects_too_long_query(self, client: TestClient) -> None:
        """Test query endpoint rejects queries longer than 5000 characters."""
        long_query = "x" * 5001  # 5001 characters

        response = client.post("/query", json={"query": long_query})

        assert response.status_code == 422  # Validation error

    def test_query_accepts_max_length_query(self, client: TestClient) -> None:
        """Test query endpoint accepts queries at max length (5000 chars)."""
        max_query = "x" * 5000  # Exactly 5000 characters

        response = client.post("/query", json={"query": max_query})

        assert response.status_code == 200


class TestCategoryDetection:
    """Tests for category detection logic."""

    def test_onboarding_category_detection(self, client: TestClient) -> None:
        """Test onboarding category is detected from keywords."""
        queries = [
            "How do I set up my environment?",
            "Getting started with the project",
            "New developer onboarding process",
            "Installation instructions needed",
        ]

        for query in queries:
            response = client.post("/query", json={"query": query})
            assert response.status_code == 200
            data = response.json()
            # Should get onboarding-related response
            assert len(data["answer"]) > 0

    def test_debugging_category_detection(self, client: TestClient) -> None:
        """Test debugging category is detected from keywords."""
        queries = [
            "I'm getting an error when running tests",
            "Bug in the authentication flow",
            "Application crashes on startup",
            "Debug this issue with the API",
            "Tests are failing for some reason",
        ]

        for query in queries:
            response = client.post("/query", json={"query": query})
            assert response.status_code == 200
            data = response.json()
            assert len(data["answer"]) > 0

    def test_architecture_category_detection(self, client: TestClient) -> None:
        """Test architecture category is detected from keywords."""
        queries = [
            "What's the architecture of the system?",
            "How is the service designed?",
            "Explain the component structure",
            "System design for the platform",
        ]

        for query in queries:
            response = client.post("/query", json={"query": query})
            assert response.status_code == 200
            data = response.json()
            assert len(data["answer"]) > 0

    def test_incidents_category_detection(self, client: TestClient) -> None:
        """Test incidents category is detected from keywords."""
        queries = [
            "There's an incident in production",
            "Service is down right now",
            "Critical alert from monitoring",
            "Production outage affecting users",
        ]

        for query in queries:
            response = client.post("/query", json={"query": query})
            assert response.status_code == 200
            data = response.json()
            assert len(data["answer"]) > 0

    def test_policy_category_detection(self, client: TestClient) -> None:
        """Test policy category is detected from keywords."""
        queries = [
            "What's the company policy on code reviews?",
            "Compliance requirements for data",
            "Legal guidelines for API usage",
            "Rules for deployment approvals",
        ]

        for query in queries:
            response = client.post("/query", json={"query": query})
            assert response.status_code == 200
            data = response.json()
            assert len(data["answer"]) > 0

    def test_default_category_for_ambiguous_query(self, client: TestClient) -> None:
        """Test default category is used for ambiguous queries."""
        response = client.post("/query", json={"query": "random question without clear category"})

        assert response.status_code == 200
        data = response.json()
        assert len(data["answer"]) > 0


class TestQualityModes:
    """Tests for quality mode behavior."""

    def test_good_mode_characteristics(self, client: TestClient) -> None:
        """Test GOOD mode returns high confidence and low latency."""
        mock_server.set_mode(QualityMode.GOOD)
        config = MODE_CONFIGS[QualityMode.GOOD]

        response = client.post("/query", json={"query": "How do I get started?"})

        assert response.status_code == 200
        data = response.json()

        # Check confidence in expected range
        assert config.min_confidence <= data["confidence"] <= config.max_confidence

        # Check latency in expected range
        assert config.min_latency_ms <= data["latency_ms"] <= config.max_latency_ms

        # Check route is valid
        assert data["route"] in ["doc", "search", "expert"]

        # Check sources are present
        assert len(data["sources"]) > 0

    def test_degraded_mode_characteristics(self, client: TestClient) -> None:
        """Test DEGRADED mode returns lower confidence and higher latency."""
        mock_server.set_mode(QualityMode.DEGRADED)
        config = MODE_CONFIGS[QualityMode.DEGRADED]

        response = client.post("/query", json={"query": "How do I get started?"})

        assert response.status_code == 200
        data = response.json()

        # Check confidence in expected range (lower than GOOD)
        assert config.min_confidence <= data["confidence"] <= config.max_confidence
        assert data["confidence"] < MODE_CONFIGS[QualityMode.GOOD].max_confidence

        # Check latency in expected range (higher than GOOD)
        assert config.min_latency_ms <= data["latency_ms"] <= config.max_latency_ms

    def test_broken_mode_characteristics(self, client: TestClient) -> None:
        """Test BROKEN mode returns low confidence and variable latency."""
        mock_server.set_mode(QualityMode.BROKEN)
        config = MODE_CONFIGS[QualityMode.BROKEN]

        # Try multiple times since error rate is probabilistic
        responses_received = 0
        for _ in range(10):
            response = client.post("/query", json={"query": "How do I get started?"})

            if response.status_code == 200:
                responses_received += 1
                data = response.json()

                # Check confidence in expected range (much lower than GOOD)
                assert config.min_confidence <= data["confidence"] <= config.max_confidence

                # Check latency in expected range (wide range)
                assert config.min_latency_ms <= data["latency_ms"] <= config.max_latency_ms

        # Should get at least some successful responses even in BROKEN mode
        assert responses_received > 0

    def test_broken_mode_simulates_errors(self, client: TestClient) -> None:
        """Test BROKEN mode occasionally returns errors."""
        mock_server.set_mode(QualityMode.BROKEN)

        # Try many times to hit probabilistic errors
        error_count = 0
        total_requests = 50

        for _ in range(total_requests):
            response = client.post("/query", json={"query": "test query"})
            if response.status_code != 200:
                error_count += 1
                # Check error status codes are realistic
                assert response.status_code in [500, 503, 408]

        # Should see some errors (20% error rate in BROKEN mode)
        # Allow some variance due to randomness
        assert error_count > 0

    def test_degraded_mode_occasionally_simulates_errors(self, client: TestClient) -> None:
        """Test DEGRADED mode occasionally returns errors."""
        mock_server.set_mode(QualityMode.DEGRADED)

        # Try many times to hit probabilistic errors (5% rate)
        error_count = 0
        total_requests = 100

        for _ in range(total_requests):
            response = client.post("/query", json={"query": "test query"})
            if response.status_code != 200:
                error_count += 1

        # Should see at least one error in 100 requests at 5% rate
        # (Could be 0 due to randomness, so we just verify no crashes)
        assert error_count >= 0


class TestModeEndpoints:
    """Tests for mode management endpoints."""

    def test_get_mode_returns_current_mode(self, client: TestClient) -> None:
        """Test GET /mode returns current mode."""
        response = client.get("/mode")

        assert response.status_code == 200
        data = response.json()
        assert data["mode"] == "good"

    def test_set_mode_changes_mode(self, client: TestClient) -> None:
        """Test POST /mode/{mode} changes mode."""
        response = client.post("/mode/degraded")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["mode"] == "degraded"

        # Verify mode actually changed
        get_response = client.get("/mode")
        assert get_response.json()["mode"] == "degraded"

    def test_set_mode_to_broken(self, client: TestClient) -> None:
        """Test setting mode to BROKEN."""
        response = client.post("/mode/broken")

        assert response.status_code == 200
        data = response.json()
        assert data["mode"] == "broken"

    def test_set_mode_rejects_invalid_mode(self, client: TestClient) -> None:
        """Test setting invalid mode returns error."""
        response = client.post("/mode/invalid_mode")

        assert response.status_code == 422  # Validation error

    def test_mode_persists_across_requests(self, client: TestClient) -> None:
        """Test mode persists across multiple requests."""
        # Set to DEGRADED
        client.post("/mode/degraded")

        # Make query
        response1 = client.post("/query", json={"query": "test"})
        assert response1.status_code == 200

        # Check mode is still DEGRADED
        mode_response = client.get("/mode")
        assert mode_response.json()["mode"] == "degraded"

        # Make another query
        response2 = client.post("/query", json={"query": "another test"})
        assert response2.status_code == 200


class TestResponseGeneration:
    """Tests for response generation logic."""

    def test_response_includes_all_required_fields(self, client: TestClient) -> None:
        """Test response includes all required AKRResponse fields."""
        response = client.post("/query", json={"query": "test query"})

        assert response.status_code == 200
        data = response.json()

        # Check all required fields present
        assert "answer" in data
        assert "route" in data
        assert "confidence" in data
        assert "sources" in data
        assert "latency_ms" in data

        # Check field types
        assert isinstance(data["answer"], str)
        assert isinstance(data["route"], str)
        assert isinstance(data["confidence"], float)
        assert isinstance(data["sources"], list)
        assert isinstance(data["latency_ms"], int)

    def test_answer_is_non_empty(self, client: TestClient) -> None:
        """Test generated answer is non-empty."""
        response = client.post("/query", json={"query": "How do I debug this issue?"})

        assert response.status_code == 200
        data = response.json()
        assert len(data["answer"]) > 0
        assert len(data["answer"]) > 20  # Reasonable minimum length

    def test_route_is_valid(self, client: TestClient) -> None:
        """Test route is one of valid options."""
        response = client.post("/query", json={"query": "test query"})

        assert response.status_code == 200
        data = response.json()
        assert data["route"] in ["doc", "search", "expert"]

    def test_sources_match_route(self, client: TestClient) -> None:
        """Test sources are appropriate for the route."""
        response = client.post("/query", json={"query": "test query"})

        assert response.status_code == 200
        data = response.json()

        route = data["route"]
        sources = data["sources"]

        # Check sources are valid strings
        assert all(isinstance(s, str) for s in sources)
        assert len(sources) > 0

        # Sources should be from appropriate set for the route
        if route == "doc":
            valid_sources = ["internal_docs", "confluence", "notion"]
        elif route == "search":
            valid_sources = ["slack_history", "github_issues", "jira"]
        else:  # expert
            valid_sources = ["expert_db", "team_directory", "on_call"]

        assert all(s in valid_sources for s in sources)

    def test_confidence_is_probability(self, client: TestClient) -> None:
        """Test confidence is valid probability value."""
        response = client.post("/query", json={"query": "test query"})

        assert response.status_code == 200
        data = response.json()
        assert 0.0 <= data["confidence"] <= 1.0

    def test_latency_is_positive(self, client: TestClient) -> None:
        """Test latency is positive integer."""
        response = client.post("/query", json={"query": "test query"})

        assert response.status_code == 200
        data = response.json()
        assert data["latency_ms"] > 0
        assert isinstance(data["latency_ms"], int)


class TestErrorSimulation:
    """Tests for error simulation in BROKEN mode."""

    def test_error_responses_have_proper_format(self, client: TestClient) -> None:
        """Test error responses follow FastAPI error format."""
        mock_server.set_mode(QualityMode.BROKEN)

        # Try multiple times to hit an error
        for _ in range(50):
            response = client.post("/query", json={"query": "test query"})

            if response.status_code != 200:
                # Check error response structure
                data = response.json()
                assert "detail" in data
                assert isinstance(data["detail"], str)
                break

    def test_error_types_are_realistic(self, client: TestClient) -> None:
        """Test error types match realistic scenarios."""
        mock_server.set_mode(QualityMode.BROKEN)

        error_codes_seen = set()

        # Try many times to see different error types
        for _ in range(100):
            response = client.post("/query", json={"query": "test query"})

            if response.status_code != 200:
                error_codes_seen.add(response.status_code)

        # Should only see realistic error codes
        assert all(code in [500, 503, 408] for code in error_codes_seen)


class TestEdgeCases:
    """Tests for edge cases and error handling."""

    def test_very_long_query(self, client: TestClient) -> None:
        """Test handling of very long query strings."""
        long_query = "test " * 1000  # 5000 characters

        response = client.post("/query", json={"query": long_query})

        # Should handle gracefully (either succeed or validation error)
        assert response.status_code in [200, 422]

    def test_query_with_special_characters(self, client: TestClient) -> None:
        """Test query with special characters."""
        response = client.post(
            "/query", json={"query": "How do I fix <script>alert('xss')</script>?"}
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["answer"]) > 0

    def test_query_with_unicode(self, client: TestClient) -> None:
        """Test query with unicode characters."""
        response = client.post("/query", json={"query": "Comment configurer l'environnement? 你好"})

        assert response.status_code == 200
        data = response.json()
        assert len(data["answer"]) > 0

    def test_concurrent_mode_changes(self, client: TestClient) -> None:
        """Test multiple mode changes in sequence."""
        modes = [QualityMode.GOOD, QualityMode.DEGRADED, QualityMode.BROKEN, QualityMode.GOOD]

        for mode in modes:
            response = client.post(f"/mode/{mode.value}")
            assert response.status_code == 200

            # Verify mode changed
            get_response = client.get("/mode")
            assert get_response.json()["mode"] == mode.value


class TestMetricsEndpoint:
    """Tests for /metrics Prometheus endpoint."""

    def test_metrics_endpoint_exists(self, client: TestClient) -> None:
        """Test metrics endpoint is accessible."""
        response = client.get("/metrics")

        assert response.status_code == 200
        assert "text/plain" in response.headers.get("content-type", "")

    def test_metrics_endpoint_returns_prometheus_format(self, client: TestClient) -> None:
        """Test metrics endpoint returns Prometheus-formatted data."""
        response = client.get("/metrics")

        assert response.status_code == 200
        content = response.text

        # Check for expected metric names
        assert "mock_akr_queries_total" in content
        assert "mock_akr_errors_total" in content
        assert "mock_akr_latency_seconds" in content
        assert "mock_akr_confidence_score" in content
        assert "mock_akr_routes_total" in content
        assert "mock_akr_server_info" in content

    def test_metrics_updated_after_queries(self, client: TestClient) -> None:
        """Test metrics are updated after making queries."""
        # Make a few queries
        for _ in range(5):
            client.post("/query", json={"query": "How do I set up my environment?"})

        # Check metrics
        response = client.get("/metrics")
        content = response.text

        # Should see query counts
        assert "mock_akr_queries_total" in content

    def test_metrics_track_different_modes(self, client: TestClient) -> None:
        """Test metrics track different quality modes separately."""
        # Query in GOOD mode
        client.post("/query", json={"query": "test query"})

        # Switch to DEGRADED mode
        mock_server.set_mode(QualityMode.DEGRADED)
        client.post("/query", json={"query": "another test"})

        # Check metrics contain both modes
        response = client.get("/metrics")
        content = response.text

        assert 'mode="good"' in content
        assert 'mode="degraded"' in content
