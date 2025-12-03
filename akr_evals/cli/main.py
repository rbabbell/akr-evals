"""AKR-Evals CLI entry point."""

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from akr_evals.core.config import load_config

__version__ = "0.1.0"

app = typer.Typer(
    name="akr-evals",
    help="AI evaluation infrastructure for the Agentic Knowledge Router (AKR) system",
    add_completion=False,
)
console = Console()

# Create sub-command group for config
config_app = typer.Typer(help="Configuration management commands")
app.add_typer(config_app, name="config")


def version_callback(value: bool) -> None:
    """Print version and exit."""
    if value:
        console.print(f"akr-evals version {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        "-v",
        help="Show version and exit",
        callback=version_callback,
        is_eager=True,
    ),
) -> None:
    """AKR-Evals: AI evaluation infrastructure for AKR system."""
    pass


def _mask_secret(value: str | None) -> str:
    """Mask sensitive values for display.

    Args:
        value: Value to mask (API key, secret, etc.)

    Returns:
        Masked value with only first few characters visible
    """
    if value is None:
        return "[dim]Not set[/dim]"

    if len(value) <= 10:
        return "***"

    # Show first 3 chars and last 3 chars
    return f"{value[:3]}...{value[-3:]}"


@config_app.command("show")
def config_show(
    config_file: Path = typer.Option(  # noqa: B008
        None,
        "--config",
        "-c",
        help="Path to config file (default: config/default.yaml)",
    ),
) -> None:
    """Display current configuration with masked secrets."""
    try:
        settings = load_config(config_file)

        console.print("\n[bold cyan]AKR-Evals Configuration[/bold cyan]\n")

        # Evaluation section
        eval_table = Table(
            title="Evaluation Settings", show_header=True, header_style="bold magenta"
        )
        eval_table.add_column("Setting", style="cyan")
        eval_table.add_column("Value", style="green")

        eval_table.add_row("Judge Model", settings.evaluation.judge_model)
        eval_table.add_row("Temperature", str(settings.evaluation.temperature))
        eval_table.add_row("Concurrency", str(settings.evaluation.concurrency))
        eval_table.add_row("Timeout (seconds)", str(settings.evaluation.timeout_seconds))

        console.print(eval_table)
        console.print()

        # Thresholds section
        thresh_table = Table(
            title="Evaluation Thresholds", show_header=True, header_style="bold magenta"
        )
        thresh_table.add_column("Threshold", style="cyan")
        thresh_table.add_column("Value", style="green")

        thresh_table.add_row("Min Accuracy", str(settings.thresholds.min_accuracy))
        thresh_table.add_row("Min Completeness", str(settings.thresholds.min_completeness))
        thresh_table.add_row("Min Helpfulness", str(settings.thresholds.min_helpfulness))
        thresh_table.add_row("Max Latency (ms)", str(settings.thresholds.max_latency_ms))

        console.print(thresh_table)
        console.print()

        # Mock AKR section
        mock_table = Table(title="Mock AKR Settings", show_header=True, header_style="bold magenta")
        mock_table.add_column("Setting", style="cyan")
        mock_table.add_column("Value", style="green")

        mock_table.add_row("Default Mode", settings.mock_akr.default_mode)
        mock_table.add_row("Port", str(settings.mock_akr.port))

        console.print(mock_table)
        console.print()

        # Database section
        db_table = Table(title="Database Settings", show_header=True, header_style="bold magenta")
        db_table.add_column("Setting", style="cyan")
        db_table.add_column("Value", style="green")

        db_table.add_row("Path", settings.database.path)

        console.print(db_table)
        console.print()

        # LangFuse section
        lf_table = Table(title="LangFuse Settings", show_header=True, header_style="bold magenta")
        lf_table.add_column("Setting", style="cyan")
        lf_table.add_column("Value", style="green")

        lf_table.add_row("Enabled", str(settings.langfuse.enabled))
        lf_table.add_row("Public Key", _mask_secret(settings.langfuse.public_key))
        lf_table.add_row("Secret Key", _mask_secret(settings.langfuse.secret_key))

        console.print(lf_table)
        console.print()

        # API Keys section
        api_table = Table(title="API Keys", show_header=True, header_style="bold magenta")
        api_table.add_column("Provider", style="cyan")
        api_table.add_column("Status", style="green")

        api_table.add_row("OpenAI", _mask_secret(settings.openai_api_key))
        api_table.add_row("Anthropic", _mask_secret(settings.anthropic_api_key))

        console.print(api_table)
        console.print()

        console.print("[dim]Note: API keys and secrets are masked for security.[/dim]\n")

    except Exception as e:
        console.print(f"[red]Error loading configuration: {e}[/red]")
        raise typer.Exit(1) from e


@config_app.command("validate")
def config_validate(
    config_file: Path = typer.Option(  # noqa: B008
        None,
        "--config",
        "-c",
        help="Path to config file (default: config/default.yaml)",
    ),
) -> None:
    """Validate configuration file and check for issues."""
    try:
        settings = load_config(config_file)

        console.print("\n[bold cyan]Configuration Validation[/bold cyan]\n")

        # Track validation status
        warnings: list[str] = []
        errors: list[str] = []

        # Check API keys
        if settings.openai_api_key is None and settings.anthropic_api_key is None:
            warnings.append("No API keys configured. LLM judge will not work.")

        # Check LangFuse
        if settings.langfuse.enabled and (
            settings.langfuse.public_key is None or settings.langfuse.secret_key is None
        ):
            warnings.append(
                "LangFuse is enabled but keys are not configured. "
                "Set LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY environment variables."
            )

        # Check thresholds
        if settings.thresholds.min_accuracy < 0.5:
            warnings.append(
                f"Min accuracy threshold is low ({settings.thresholds.min_accuracy}). "
                "Consider increasing for better quality."
            )

        # Check database path
        db_path = Path(settings.database.path)
        db_dir = db_path.parent
        if not db_dir.exists():
            warnings.append(
                f"Database directory does not exist: {db_dir}. "
                "It will be created on first run."
            )

        # Print results
        if errors:
            console.print("[red]✗ Validation failed:[/red]\n")
            for error in errors:
                console.print(f"  [red]✗[/red] {error}")
            console.print()
            raise typer.Exit(1)

        if warnings:
            console.print("[yellow]⚠ Validation passed with warnings:[/yellow]\n")
            for warning in warnings:
                console.print(f"  [yellow]⚠[/yellow] {warning}")
            console.print()
        else:
            console.print("[green]✓ Configuration is valid![/green]\n")

        # Show config summary
        console.print(f"[dim]Judge Model:[/dim] {settings.evaluation.judge_model}")
        console.print(f"[dim]Concurrency:[/dim] {settings.evaluation.concurrency}")
        console.print(f"[dim]Min Accuracy:[/dim] {settings.thresholds.min_accuracy}")
        console.print(f"[dim]Database:[/dim] {settings.database.path}")
        console.print()

    except Exception as e:
        console.print(f"\n[red]✗ Configuration error: {e}[/red]\n")
        raise typer.Exit(1) from e


if __name__ == "__main__":
    app()
