"""AKR-Evals CLI entry point."""

# IMPORTANT: Load .env BEFORE any other imports
# This ensures OPENAI_API_KEY is available to LiteLLM at import time
from dotenv import load_dotenv

load_dotenv()

import asyncio
import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.progress import BarColumn, Progress, TextColumn, TimeRemainingColumn
from rich.table import Table

from akr_evals.cli.formatters import format_comparison, format_run_list, format_run_summary
from akr_evals.core.comparison import ComparisonEngine
from akr_evals.core.config import load_config
from akr_evals.core.dataset import DatasetManager, DatasetNotFoundError
from akr_evals.core.results import ResultsManager, RunNotFoundError
from akr_evals.core.runner import EvalRunner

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

        # Check API keys - now aware of fallback behavior
        has_openai = settings.openai_api_key is not None
        has_anthropic = settings.anthropic_api_key is not None

        if not has_openai and not has_anthropic:
            warnings.append(
                "No API keys configured. LLM judge will not work. "
                "Set OPENAI_API_KEY or ANTHROPIC_API_KEY environment variable."
            )

        # Check LangFuse
        if settings.langfuse.enabled:
            has_langfuse_keys = (
                settings.langfuse_public_key is not None and
                settings.langfuse_secret_key is not None
            )

            if not has_langfuse_keys:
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
                f"Database directory does not exist: {db_dir}. It will be created on first run."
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
            console.print(f"[yellow]No datasets found in {data_dir}[/yellow]\n")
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
        console.print("[red]Error: Required API key not found in environment.[/red]\n")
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
            console.print(f"Valid categories: {', '.join([c.value for c in Category])}")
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
            console.print(f"Valid modes: {', '.join([m.value for m in QualityMode])}")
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


@app.command("run")
def run(
    dataset_version: str = typer.Argument(..., help="Dataset version to evaluate (e.g., 'v1')"),
    akr_url: str = typer.Option(  # noqa: B008
        "http://localhost:8000/query",
        "--akr-url",
        "-u",
        help="AKR endpoint URL",
    ),
    config_file: Path = typer.Option(  # noqa: B008
        None,
        "--config",
        "-c",
        help="Path to config file (default: config/default.yaml)",
    ),
    mock_mode: str = typer.Option(  # noqa: B008
        "good",
        "--mock-mode",
        "-m",
        help="Mock AKR mode (good/degraded/broken)",
    ),
    limit: int = typer.Option(  # noqa: B008
        None,
        "--limit",
        "-l",
        help="Limit number of test cases (useful for testing)",
    ),
    fail_on_regression: bool = typer.Option(  # noqa: B008
        False,
        "--fail-on-regression",
        help="Exit with code 1 if pass rate is below 90%",
    ),
) -> None:
    """Run evaluation on a dataset.

    This command loads a test dataset, queries the AKR endpoint for each test case,
    evaluates the responses using LLM judges, and stores the results in DuckDB.
    """
    try:
        # Load config
        settings = load_config(config_file)

        # Create EvalRunner
        runner = EvalRunner(
            akr_url=akr_url,
            config=settings,
        )

        console.print("\n[bold cyan]Starting Evaluation Run[/bold cyan]\n")
        console.print(f"[dim]Dataset:[/dim] {dataset_version}")
        console.print(f"[dim]AKR URL:[/dim] {akr_url}")
        console.print(f"[dim]Mock Mode:[/dim] {mock_mode}")
        console.print(f"[dim]Concurrency:[/dim] {settings.evaluation.concurrency}")
        console.print(f"[dim]Judge Model:[/dim] {settings.evaluation.judge_model}")
        if limit:
            console.print(f"[dim]Limit:[/dim] {limit} test cases")
        console.print()

        # Load dataset to get count
        dataset_manager = DatasetManager()
        dataset = dataset_manager.load(dataset_version)
        total_count = limit if limit else len(dataset.test_cases)

        # Create progress bar
        with Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TextColumn("({task.completed}/{task.total})"),
            TimeRemainingColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("Evaluating test cases...", total=total_count)

            def update_progress(completed: int, _total: int) -> None:
                """Update progress bar."""
                progress.update(task, completed=completed)

            # Run evaluation
            summary = asyncio.run(
                runner.run(
                    dataset_version=dataset_version,
                    config_name=config_file.stem if config_file else "default",
                    mock_mode=mock_mode,
                    limit=limit,
                    progress_callback=update_progress,
                )
            )

        # Display results
        console.print("\n[bold green]✓ Evaluation Complete![/bold green]\n")
        format_run_summary(summary, console)

        # Check for regression if requested
        if fail_on_regression:
            if summary.pass_rate < 90.0:
                msg = f"\n[bold red]✗ Pass rate ({summary.pass_rate:.1f}%)"
                msg += " is below 90% threshold[/bold red]"
                console.print(msg)
                sys.exit(1)
            else:
                msg = f"\n[green]✓ Pass rate ({summary.pass_rate:.1f}%) meets threshold[/green]"
                console.print(msg)

    except DatasetNotFoundError as e:
        console.print(f"[red]Dataset not found: {e}[/red]")
        sys.exit(2)
    except Exception as e:
        console.print(f"[red]Error running evaluation: {e}[/red]")
        import traceback

        console.print(f"[dim]{traceback.format_exc()}[/dim]")
        sys.exit(2)


@app.command("compare")
def compare(
    baseline: str = typer.Argument(..., help="Baseline run ID"),
    comparison: str = typer.Argument(..., help="Comparison run ID"),
    show_flipped: int = typer.Option(  # noqa: B008
        10,
        "--show-flipped",
        "-f",
        help="Number of flipped test cases to show",
    ),
    fail_on_regression: bool = typer.Option(  # noqa: B008
        False,
        "--fail-on-regression",
        help="Exit with code 1 if regression is detected",
    ),
) -> None:
    """Compare two evaluation runs for regression detection.

    This command compares pass rates, scores, and individual test case results
    between two runs. It uses statistical significance testing to determine if
    changes are meaningful or just random variation.
    """
    try:
        # Create ComparisonEngine
        engine = ComparisonEngine()

        console.print("\n[bold cyan]Comparing Evaluation Runs[/bold cyan]\n")

        # Run comparison
        comparison_result = engine.compare(baseline, comparison)

        # Display results
        format_comparison(comparison_result, console, show_flipped_limit=show_flipped)

        # Check for regression if requested
        if fail_on_regression:
            if comparison_result.is_significant and (
                comparison_result.pass_rate_delta < 0 or comparison_result.avg_score_delta < 0
            ):
                console.print("\n[bold red]✗ Regression detected - exiting with code 1[/bold red]")
                sys.exit(1)
            else:
                console.print("\n[green]✓ No regression detected[/green]")

    except RunNotFoundError as e:
        console.print(f"[red]Run not found: {e}[/red]")
        sys.exit(2)
    except Exception as e:
        console.print(f"[red]Error comparing runs: {e}[/red]")
        import traceback

        console.print(f"[dim]{traceback.format_exc()}[/dim]")
        sys.exit(2)


@app.command("report")
def report(
    run_id: str = typer.Argument(..., help="Run ID to generate report for"),
    format_type: str = typer.Option(  # noqa: B008
        "table",
        "--format",
        "-f",
        help="Output format (table/json/csv)",
    ),
    output_file: Path = typer.Option(  # noqa: B008
        None,
        "--output",
        "-o",
        help="Output file (default: stdout)",
    ),
    category: str = typer.Option(  # noqa: B008
        None,
        "--category",
        help="Filter by category",
    ),
    passed: bool = typer.Option(  # noqa: B008
        None,
        "--passed/--failed",
        help="Filter by pass/fail status",
    ),
) -> None:
    """Generate a report for an evaluation run.

    Supports multiple output formats:
    - table: Pretty-printed Rich table (default)
    - json: JSON format for programmatic access
    - csv: CSV format for spreadsheet import
    """
    try:
        # Load results
        manager = ResultsManager()
        summary = manager.get_run(run_id)

        if summary is None:
            console.print(f"[red]Run not found: {run_id}[/red]")
            sys.exit(2)

        # Load detailed results
        results = manager.get_results(
            run_id=run_id,
            category=category,
            passed=passed,
            limit=10000,
        )

        # Generate report based on format
        if format_type == "table":
            # Display summary
            format_run_summary(summary, console)

            # Display detailed results table
            if results:
                msg = f"\n[bold cyan]Detailed Results ({len(results)} test cases)[/bold cyan]\n"
                console.print(msg)

                results_table = Table(show_header=True, header_style="bold magenta")
                results_table.add_column("Test ID", style="cyan")
                results_table.add_column("Category", style="white")
                results_table.add_column("Status", justify="center")
                results_table.add_column("Score", justify="right")
                results_table.add_column("Latency (ms)", justify="right")

                for result in results[:50]:  # Limit to 50 for readability
                    # Extract category from test_case_id
                    category_prefix = result.test_case_id.split("_")[0]
                    category_map = {
                        "onb": "onboarding",
                        "dbg": "debugging",
                        "arc": "architecture",
                        "inc": "incidents",
                        "pol": "policy",
                    }
                    test_category = category_map.get(category_prefix, "unknown")

                    status = "[green]✓ Pass[/green]" if result.passed else "[red]✗ Fail[/red]"

                    results_table.add_row(
                        result.test_case_id,
                        test_category,
                        status,
                        f"{result.overall_score:.3f}",
                        str(result.akr_response.latency_ms),
                    )

                console.print(results_table)

                if len(results) > 50:
                    console.print(f"\n[dim]({len(results) - 50} more results not shown)[/dim]")

        elif format_type == "json":
            import json

            # Build JSON structure
            report_data = {
                "run_id": summary.run_id,
                "dataset_version": summary.dataset_version,
                "started_at": summary.started_at.isoformat(),
                "completed_at": summary.completed_at.isoformat(),
                "total_count": summary.total_count,
                "passed_count": summary.passed_count,
                "failed_count": summary.failed_count,
                "pass_rate": summary.pass_rate,
                "avg_overall_score": summary.avg_overall_score,
                "total_cost_usd": summary.total_cost_usd,
                "by_category": {
                    cat: {
                        "total": stats.total,
                        "passed": stats.passed,
                        "failed": stats.failed,
                        "avg_score": stats.avg_score,
                    }
                    for cat, stats in summary.by_category.items()
                },
                "results": [
                    {
                        "test_case_id": r.test_case_id,
                        "passed": r.passed,
                        "overall_score": r.overall_score,
                        "latency_ms": r.akr_response.latency_ms,
                        "route": r.akr_response.route,
                    }
                    for r in results
                ],
            }

            json_str = json.dumps(report_data, indent=2)

            if output_file:
                output_file.write_text(json_str)
                console.print(f"[green]✓ Report saved to {output_file}[/green]")
            else:
                console.print(json_str)

        elif format_type == "csv":
            import csv
            import io

            # Build CSV
            output = io.StringIO()
            writer = csv.writer(output)

            # Header
            writer.writerow(
                [
                    "test_case_id",
                    "passed",
                    "overall_score",
                    "latency_ms",
                    "route",
                    "confidence",
                ]
            )

            # Data rows
            for r in results:
                writer.writerow(
                    [
                        r.test_case_id,
                        r.passed,
                        r.overall_score,
                        r.akr_response.latency_ms,
                        r.akr_response.route,
                        r.akr_response.confidence,
                    ]
                )

            csv_str = output.getvalue()

            if output_file:
                output_file.write_text(csv_str)
                console.print(f"[green]✓ Report saved to {output_file}[/green]")
            else:
                console.print(csv_str)

        else:
            console.print(f"[red]Unknown format: {format_type}[/red]")
            console.print("Valid formats: table, json, csv")
            sys.exit(2)

    except RunNotFoundError as e:
        console.print(f"[red]Run not found: {e}[/red]")
        sys.exit(2)
    except Exception as e:
        console.print(f"[red]Error generating report: {e}[/red]")
        import traceback

        console.print(f"[dim]{traceback.format_exc()}[/dim]")
        sys.exit(2)


@app.command("list")
def list_runs(
    limit: int = typer.Option(  # noqa: B008
        20,
        "--limit",
        "-l",
        help="Maximum number of runs to show",
    ),
    dataset: str = typer.Option(  # noqa: B008
        None,
        "--dataset",
        "-d",
        help="Filter by dataset version",
    ),
) -> None:
    """List recent evaluation runs."""
    try:
        manager = ResultsManager()

        # Get all runs
        all_runs = manager.list_runs()

        # Filter by dataset if requested
        runs = (
            [r for r in all_runs if r.dataset_version == dataset] if dataset else all_runs
        )

        if not runs:
            if dataset:
                console.print(f"[yellow]No runs found for dataset '{dataset}'[/yellow]")
            else:
                console.print("[yellow]No evaluation runs found[/yellow]")
            return

        # Display using formatter
        format_run_list(runs, console, limit=limit)

    except Exception as e:
        console.print(f"[red]Error listing runs: {e}[/red]")
        sys.exit(2)


@app.command("show")
def show_run(
    run_id: str = typer.Argument(..., help="Run ID to display"),
) -> None:
    """Show detailed information about an evaluation run."""
    try:
        manager = ResultsManager()
        summary = manager.get_run(run_id)

        if summary is None:
            console.print(f"[red]Run not found: {run_id}[/red]")
            sys.exit(2)

        # Display using formatter
        format_run_summary(summary, console)

    except RunNotFoundError as e:
        console.print(f"[red]Run not found: {e}[/red]")
        sys.exit(2)
    except Exception as e:
        console.print(f"[red]Error showing run: {e}[/red]")
        sys.exit(2)


@app.command("api")
def api_server(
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
    reload: bool = typer.Option(  # noqa: B008
        False,
        "--reload",
        help="Enable auto-reload for development",
    ),
) -> None:
    """Start the REST API server.

    This command starts the FastAPI server for programmatic access to
    AKR-Evals functionality via REST API.

    The API provides endpoints for:
    - Running evaluations
    - Comparing runs
    - Querying results
    - Managing datasets

    Access the interactive API documentation at:
    - Swagger UI: http://{host}:{port}/docs
    - ReDoc: http://{host}:{port}/redoc
    """
    try:
        import uvicorn

        console.print("\n[bold cyan]Starting AKR-Evals API Server[/bold cyan]\n")
        console.print(f"[dim]Host:[/dim] {host}")
        console.print(f"[dim]Port:[/dim] {port}")
        console.print(f"[dim]Reload:[/dim] {reload}")
        console.print(f"[dim]API Docs:[/dim] http://{host}:{port}/docs")
        console.print(f"[dim]Health:[/dim] http://{host}:{port}/health\n")
        console.print("[green]Press CTRL+C to stop the server[/green]\n")

        # Start server
        uvicorn.run(
            "akr_evals.api.app:app",
            host=host,
            port=port,
            reload=reload,
            log_level="info",
        )

    except KeyboardInterrupt:
        console.print("\n[yellow]Server stopped by user[/yellow]")
    except Exception as e:
        console.print(f"[red]Error starting API server: {e}[/red]")
        sys.exit(2)


@app.command("dashboard")
def dashboard_server(
    port: int = typer.Option(  # noqa: B008
        8501,
        "--port",
        "-p",
        help="Port to run dashboard on",
    ),
) -> None:
    """Start the Streamlit dashboard.

    This command starts the Streamlit dashboard for visualizing evaluation results,
    comparing runs, and exploring test case performance.

    The dashboard provides:
    - Overview page with recent runs and trends
    - Run detail page with charts and breakdowns
    - Category performance analysis
    - Failed test case inspection
    """
    try:
        import subprocess

        console.print("\n[bold cyan]Starting AKR-Evals Dashboard[/bold cyan]\n")
        console.print(f"[dim]Port:[/dim] {port}")
        console.print(f"[dim]URL:[/dim] http://localhost:{port}\n")
        console.print("[green]Press CTRL+C to stop the dashboard[/green]\n")

        # Start Streamlit server
        subprocess.run(  # noqa: S603, S607
            [
                "streamlit",
                "run",
                "akr_evals/dashboard/app.py",
                "--server.port",
                str(port),
                "--server.headless",
                "true",
            ],
            check=True,
        )

    except KeyboardInterrupt:
        console.print("\n[yellow]Dashboard stopped by user[/yellow]")
    except FileNotFoundError:
        console.print("[red]Error: Streamlit not found. Please install dependencies:[/red]")
        console.print("  uv sync")
        sys.exit(2)
    except Exception as e:
        console.print(f"[red]Error starting dashboard: {e}[/red]")
        sys.exit(2)


if __name__ == "__main__":
    app()
