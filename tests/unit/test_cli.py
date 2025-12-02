"""Tests for CLI entry point."""

from typer.testing import CliRunner

from akr_evals.cli.main import __version__, app

runner = CliRunner()


def test_help_command() -> None:
    """Test --help flag works."""
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "AI evaluation infrastructure" in result.stdout


def test_version_command() -> None:
    """Test --version flag works."""
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.stdout
    assert "akr-evals version" in result.stdout


def test_version_short_flag() -> None:
    """Test -v flag works."""
    result = runner.invoke(app, ["-v"])
    assert result.exit_code == 0
    assert __version__ in result.stdout
