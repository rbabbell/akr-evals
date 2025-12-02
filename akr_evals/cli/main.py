"""AKR-Evals CLI entry point."""

import typer
from rich.console import Console

__version__ = "0.1.0"

app = typer.Typer(
    name="akr-evals",
    help="AI evaluation infrastructure for the Agentic Knowledge Router (AKR) system",
    add_completion=False,
)
console = Console()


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


if __name__ == "__main__":
    app()
