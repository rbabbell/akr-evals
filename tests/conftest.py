"""Shared pytest fixtures for all tests."""

import pytest

from akr_evals.core.schemas import AKRResponse, Category, Difficulty, TestCase


@pytest.fixture
def sample_test_case_onboarding() -> TestCase:
    """Sample test case for onboarding category.

    Returns:
        TestCase with onboarding query about dev environment setup
    """
    return TestCase(
        id="onb_001",
        category=Category.ONBOARDING,
        query="How do I set up my development environment?",
        expected_route="doc",
        expected_entities=["setup", "environment", "configuration"],
        reference_answer=(
            "To set up your development environment, follow these steps: "
            "1. Install dependencies, 2. Configure environment variables, "
            "3. Run initialization script."
        ),
        difficulty=Difficulty.EASY,
        metadata={"tags": ["setup", "beginner"]},
    )


@pytest.fixture
def sample_test_case_debugging() -> TestCase:
    """Sample test case for debugging category.

    Returns:
        TestCase with debugging query about build failures
    """
    return TestCase(
        id="deb_001",
        category=Category.DEBUGGING,
        query="Why is my build failing with error X?",
        expected_route="search",
        expected_entities=["build", "error", "compilation"],
        reference_answer=(
            "Common build failures are often caused by missing dependencies, "
            "configuration errors, or version mismatches. Check your build logs "
            "for specific error messages and verify all dependencies are installed."
        ),
        difficulty=Difficulty.MEDIUM,
        metadata={"tags": ["build", "troubleshooting"]},
    )


@pytest.fixture
def correct_akr_response_doc() -> AKRResponse:
    """AKR response with correct route='doc'.

    Returns:
        AKRResponse routed to documentation with high confidence
    """
    return AKRResponse(
        answer=(
            "To set up your development environment, please follow our Getting Started guide..."
        ),
        route="doc",
        confidence=0.95,
        sources=["internal_docs/setup.md"],
        latency_ms=342,
    )


@pytest.fixture
def incorrect_akr_response_search() -> AKRResponse:
    """AKR response with route='search' (incorrect for doc queries).

    Returns:
        AKRResponse routed to search instead of expected route
    """
    return AKRResponse(
        answer="Let me search for setup information...",
        route="search",
        confidence=0.72,
        sources=["search_results"],
        latency_ms=523,
    )


@pytest.fixture
def correct_akr_response_search() -> AKRResponse:
    """AKR response with correct route='search'.

    Returns:
        AKRResponse routed to search with moderate confidence
    """
    return AKRResponse(
        answer="Here are the search results for your build error...",
        route="search",
        confidence=0.82,
        sources=["search_index", "kb_articles"],
        latency_ms=456,
    )
