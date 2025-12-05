"""Smoke tests for dashboard app."""

from pathlib import Path


def test_dashboard_app_imports() -> None:
    """Test that dashboard app can be imported without errors."""
    from akr_evals.dashboard import app  # noqa: F401


def test_dashboard_pages_import() -> None:
    """Test that dashboard pages can be imported without errors."""
    from akr_evals.dashboard.pages import comparison, cost, overview, run_detail  # noqa: F401


def test_dashboard_app_file_exists() -> None:
    """Test that the dashboard app file exists."""
    app_file = Path("akr_evals/dashboard/app.py")
    assert app_file.exists(), "Dashboard app.py file should exist"


def test_dashboard_pages_exist() -> None:
    """Test that dashboard page files exist."""
    overview_file = Path("akr_evals/dashboard/pages/overview.py")
    run_detail_file = Path("akr_evals/dashboard/pages/run_detail.py")
    comparison_file = Path("akr_evals/dashboard/pages/comparison.py")
    cost_file = Path("akr_evals/dashboard/pages/cost.py")

    assert overview_file.exists(), "Overview page should exist"
    assert run_detail_file.exists(), "Run detail page should exist"
    assert comparison_file.exists(), "Comparison page should exist"
    assert cost_file.exists(), "Cost page should exist"
