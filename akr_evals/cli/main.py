"""AKR-Evals CLI entry point."""

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from akr_evals.core.config import load_config
from akr_evals.core.dataset import DatasetManager, DatasetNotFoundError

__version__ = "0.1.0"

app = typer.Typer(
    name="akr-evals",
    help="AI evaluation infrastructure for the Agentic Knowledge Router (AKR) system",
    add_completion=False,
)
console = Console()

# Create sub-command groups
config_app = typer.Typer(help="Configuration management commands")
app.add_typer(config_app, name="config")

dataset_app = typer.Typer(help="Dataset management commands")
app.add_typer(dataset_app, name="dataset")

mock_app = typer.Typer(help="Mock AKR server commands")
app.add_typer(mock_app, name="mock")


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


@dataset_app.command("list")
def dataset_list(
    data_dir: Path = typer.Option(  # noqa: B008
        "data/test_cases",
        "--data-dir",
        "-d",
        help="Directory containing test datasets",
    ),
) -> None:
    """List available dataset versions."""
    try:
        manager = DatasetManager(data_dir=data_dir)
        versions = manager.list_versions()

        if not versions:
            console.print(
                f"[yellow]No datasets found in {data_dir}[/yellow]\n"
            )
            return

        console.print("\n[bold cyan]Available Datasets[/bold cyan]\n")

        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Version", style="cyan")
        table.add_column("Status", style="green")

        for version in versions:
            # Check if dataset is valid
            errors = manager.validate(version)
            if not errors:
                status = "[green]✓ Valid[/green]"
            else:
                status = f"[red]✗ {len(errors)} errors[/red]"
            table.add_row(version, status)

        console.print(table)
        console.print()

    except Exception as e:
        console.print(f"[red]Error listing datasets: {e}[/red]")
        raise typer.Exit(1) from e


@dataset_app.command("info")
def dataset_info(
    version: str = typer.Argument(..., help="Dataset version (e.g., 'v1')"),
    data_dir: Path = typer.Option(  # noqa: B008
        "data/test_cases",
        "--data-dir",
        "-d",
        help="Directory containing test datasets",
    ),
) -> None:
    """Show information about a dataset version."""
    try:
        manager = DatasetManager(data_dir=data_dir)
        info = manager.get_info(version)

        console.print(f"\n[bold cyan]Dataset: {version}[/bold cyan]\n")

        # Overview section
        overview_table = Table(title="Overview", show_header=True, header_style="bold magenta")
        overview_table.add_column("Property", style="cyan")
        overview_table.add_column("Value", style="green")

        overview_table.add_row("Version", info["version"])
        overview_table.add_row("Created", info["created_at"])
        overview_table.add_row("Description", info["description"])
        overview_table.add_row("Generator Model", info["generator_model"])
        overview_table.add_row("Total Test Cases", str(info["total_count"]))

        console.print(overview_table)
        console.print()

        # Category breakdown
        category_table = Table(
            title="Test Cases by Category", show_header=True, header_style="bold magenta"
        )
        category_table.add_column("Category", style="cyan")
        category_table.add_column("Count", style="green", justify="right")

        for category, count in sorted(info["by_category"].items()):
            if count > 0:
                category_table.add_row(category.title(), str(count))

        console.print(category_table)
        console.print()

        # Difficulty breakdown
        difficulty_table = Table(
            title="Test Cases by Difficulty", show_header=True, header_style="bold magenta"
        )
        difficulty_table.add_column("Difficulty", style="cyan")
        difficulty_table.add_column("Count", style="green", justify="right")

        for difficulty, count in sorted(info["by_difficulty"].items()):
            if count > 0:
                difficulty_table.add_row(difficulty.title(), str(count))

        console.print(difficulty_table)
        console.print()

    except DatasetNotFoundError as e:
        console.print(f"[red]Dataset not found: {e}[/red]")
        raise typer.Exit(1) from e
    except Exception as e:
        console.print(f"[red]Error loading dataset info: {e}[/red]")
        raise typer.Exit(1) from e


@dataset_app.command("validate")
def dataset_validate(
    version: str = typer.Argument(..., help="Dataset version to validate (e.g., 'v1')"),
    data_dir: Path = typer.Option(  # noqa: B008
        "data/test_cases",
        "--data-dir",
        "-d",
        help="Directory containing test datasets",
    ),
) -> None:
    """Validate a dataset and report any errors."""
    try:
        manager = DatasetManager(data_dir=data_dir)

        console.print(f"\n[bold cyan]Validating Dataset: {version}[/bold cyan]\n")

        errors = manager.validate(version)

        if not errors:
            console.print("[green]✓ Dataset is valid![/green]\n")

            # Show summary
            info = manager.get_info(version)
            console.print(f"[dim]Total test cases:[/dim] {info['total_count']}")
            # Count categories with at least one test case
            category_count = len([c for c, count in info["by_category"].items() if count > 0])
            console.print(f"[dim]Categories:[/dim] {category_count}")
            console.print()
        else:
            console.print(f"[red]✗ Found {len(errors)} validation errors:[/red]\n")
            for i, error in enumerate(errors, 1):
                console.print(f"  {i}. {error}")
            console.print()
            raise typer.Exit(1)

    except Exception as e:
        console.print(f"[red]Error validating dataset: {e}[/red]")
        raise typer.Exit(1) from e


@app.command("generate")
def generate(
    version: str = typer.Option(  # noqa: B008
        ..., "--version", "-v", help="Dataset version to create (e.g., 'v1')"
    ),
    count: int = typer.Option(  # noqa: B008
        60, "--count", "-c", help="Number of test cases per category"
    ),
    categories: list[str] = typer.Option(  # noqa: B008
        None,
        "--category",
        help="Specific categories to generate (default: all)",
    ),
    model: str = typer.Option(  # noqa: B008
        "gpt-4o", "--model", "-m", help="LLM model to use for generation"
    ),
    data_dir: Path = typer.Option(  # noqa: B008
        "data/test_cases",
        "--data-dir",
        "-d",
        help="Directory to save generated datasets",
    ),
) -> None:
    """Generate synthetic test cases using LLM."""
    import asyncio

    from rich.progress import Progress, SpinnerColumn, TextColumn

    from akr_evals.core.generator import TestCaseGenerator
    from akr_evals.core.schemas import Category
    from akr_evals.llm.client import LLMClient

    # Check for API key
    client = LLMClient(model=model)
    if not client.check_api_key():
        console.print(
            "[red]Error: Required API key not found in environment.[/red]\n"
        )
        if model.startswith("gpt"):
            console.print("Please set OPENAI_API_KEY environment variable.")
        elif model.startswith("claude"):
            console.print("Please set ANTHROPIC_API_KEY environment variable.")
        raise typer.Exit(1)

    # Determine which categories to generate
    if categories:
        try:
            category_list = [Category(cat.lower()) for cat in categories]
        except ValueError as e:
            console.print(f"[red]Invalid category: {e}[/red]")
            console.print(
                f"Valid categories: {', '.join([c.value for c in Category])}"
            )
            raise typer.Exit(1) from e
    else:
        category_list = list(Category)

    # Build counts dict
    counts = dict.fromkeys(category_list, count)

    # Create generator
    generator = TestCaseGenerator(client=client, data_dir=data_dir)

    console.print(f"\n[bold cyan]Generating Dataset: {version}[/bold cyan]\n")
    console.print(f"[dim]Model:[/dim] {model}")
    console.print(f"[dim]Categories:[/dim] {', '.join([c.value for c in category_list])}")
    console.print(f"[dim]Count per category:[/dim] {count}")
    console.print(f"[dim]Total test cases:[/dim] {len(category_list) * count}\n")

    # Generate dataset with progress indicator
    async def run_generation() -> None:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress.add_task(description="Generating test cases...", total=None)
            return await generator.generate_dataset(version, counts)

    try:
        dataset = asyncio.run(run_generation())

        # Display summary
        console.print("[green]✓ Dataset generated successfully![/green]\n")

        # Summary table
        summary_table = Table(
            title="Generation Summary", show_header=True, header_style="bold magenta"
        )
        summary_table.add_column("Metric", style="cyan")
        summary_table.add_column("Value", style="green")

        summary_table.add_row("Version", dataset.version)
        summary_table.add_row("Total Test Cases", str(len(dataset)))
        summary_table.add_row("Model Used", dataset.generator_model)
        summary_table.add_row("Saved To", str(data_dir / version))

        console.print(summary_table)
        console.print()

        # Category breakdown
        cat_table = Table(
            title="Test Cases by Category", show_header=True, header_style="bold magenta"
        )
        cat_table.add_column("Category", style="cyan")
        cat_table.add_column("Count", style="green", justify="right")

        for category, cases in dataset.by_category.items():
            if cases:
                cat_table.add_row(category.value.title(), str(len(cases)))

        console.print(cat_table)
        console.print()

        console.print(f"[dim]View dataset: akr-evals dataset info {version}[/dim]")
        console.print(f"[dim]Validate dataset: akr-evals dataset validate {version}[/dim]\n")

    except Exception as e:
        console.print(f"[red]Error generating dataset: {e}[/red]")
        raise typer.Exit(1) from e


@mock_app.command("start")
def mock_start(
    mode: str = typer.Option(  # noqa: B008
        "good",
        "--mode",
        "-m",
        help="Quality mode (good/degraded/broken)",
    ),
    port: int = typer.Option(  # noqa: B008
        8000,
        "--port",
        "-p",
        help="Port to run server on",
    ),
    host: str = typer.Option(  # noqa: B008
        "127.0.0.1",
        "--host",
        "-h",
        help="Host to bind server to",
    ),
) -> None:
    """Start mock AKR server for testing."""
    try:
        import uvicorn

        from akr_evals.mock_akr.server import QualityMode, mock_server

        # Validate and set mode
        try:
            quality_mode = QualityMode(mode.lower())
            mock_server.set_mode(quality_mode)
        except ValueError as e:
            console.print(f"[red]Invalid mode: {mode}[/red]")
            console.print(
                f"Valid modes: {', '.join([m.value for m in QualityMode])}"
            )
            raise typer.Exit(1) from e

        console.print("\n[bold cyan]Starting Mock AKR Server[/bold cyan]\n")
        console.print(f"[dim]Mode:[/dim] {quality_mode.value}")
        console.print(f"[dim]Host:[/dim] {host}")
        console.print(f"[dim]Port:[/dim] {port}")
        console.print(f"[dim]URL:[/dim] http://{host}:{port}\n")
        console.print("[green]Press CTRL+C to stop the server[/green]\n")

        # Start server
        uvicorn.run(
            "akr_evals.mock_akr.server:app",
            host=host,
            port=port,
            log_level="info",
        )

    except KeyboardInterrupt:
        console.print("\n[yellow]Server stopped by user[/yellow]")
    except Exception as e:
        console.print(f"[red]Error starting server: {e}[/red]")
        raise typer.Exit(1) from e


if __name__ == "__main__":
    app()
