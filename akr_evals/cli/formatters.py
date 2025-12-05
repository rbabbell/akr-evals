"""Rich output formatting helpers for CLI."""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from akr_evals.core.schemas import RunComparison, RunSummary

# ruff: noqa: S105 - False positives on style variable names


def format_run_summary(summary: RunSummary, console: Console | None = None) -> None:
    """Format and display a RunSummary with Rich tables.

    Args:
        summary: The RunSummary to display
        console: Optional Rich Console (creates default if None)
    """
    if console is None:
        console = Console()

    # Header panel
    header_text = Text()
    header_text.append("Run ID: ", style="bold cyan")
    header_text.append(f"{summary.run_id}\n", style="white")
    header_text.append("Dataset: ", style="bold cyan")
    header_text.append(f"{summary.dataset_version} | ", style="white")
    header_text.append("Config: ", style="bold cyan")
    header_text.append(f"{summary.config_name} | ", style="white")
    header_text.append("Mock Mode: ", style="bold cyan")
    header_text.append(f"{summary.mock_mode}\n", style="white")
    header_text.append("Started: ", style="bold cyan")
    header_text.append(f"{summary.started_at.strftime('%Y-%m-%d %H:%M:%S UTC')}\n", style="white")
    header_text.append("Completed: ", style="bold cyan")
    header_text.append(f"{summary.completed_at.strftime('%Y-%m-%d %H:%M:%S UTC')}", style="white")

    console.print(Panel(header_text, title="Evaluation Run Summary", border_style="cyan"))

    # Overall results table
    overall_table = Table(title="Overall Results", show_header=True, header_style="bold magenta")
    overall_table.add_column("Metric", style="cyan")
    overall_table.add_column("Value", justify="right")

    overall_table.add_row("Total Tests", str(summary.total_count))

    # Pass rate with color coding
    pass_rate = summary.pass_rate
    if pass_rate >= 90:
        pass_rate_style = "bold green"
    elif pass_rate >= 70:
        pass_rate_style = "bold yellow"
    else:
        pass_rate_style = "bold red"

    overall_table.add_row(
        "Passed",
        f"[{pass_rate_style}]{summary.passed_count} ({pass_rate:.1f}%)[/{pass_rate_style}]",
    )
    overall_table.add_row("Failed", f"[red]{summary.failed_count}[/red]")

    if summary.error_count > 0:
        overall_table.add_row("Errors", f"[bold red]{summary.error_count}[/bold red]")

    overall_table.add_row("", "")  # Separator
    overall_table.add_row("Avg Overall Score", f"{summary.avg_overall_score:.3f}")
    overall_table.add_row("Avg Accuracy", f"{summary.avg_accuracy:.3f}")
    overall_table.add_row("Avg Completeness", f"{summary.avg_completeness:.3f}")
    overall_table.add_row("Avg Helpfulness", f"{summary.avg_helpfulness:.3f}")
    overall_table.add_row("", "")  # Separator
    overall_table.add_row("Total Cost", f"[cyan]${summary.total_cost_usd:.4f}[/cyan]")

    console.print(overall_table)
    console.print()

    # Category breakdown table
    if summary.by_category:
        category_table = Table(
            title="Results by Category", show_header=True, header_style="bold magenta"
        )
        category_table.add_column("Category", style="cyan")
        category_table.add_column("Total", justify="right")
        category_table.add_column("Passed", justify="right")
        category_table.add_column("Failed", justify="right")
        category_table.add_column("Pass Rate", justify="right")
        category_table.add_column("Avg Score", justify="right")

        for category, stats in sorted(summary.by_category.items()):
            cat_pass_rate = (stats.passed / stats.total * 100) if stats.total > 0 else 0.0

            # Color code pass rate
            if cat_pass_rate >= 90:
                pass_rate_style = "green"
            elif cat_pass_rate >= 70:
                pass_rate_style = "yellow"
            else:
                pass_rate_style = "red"

            category_table.add_row(
                category.title(),
                str(stats.total),
                f"[green]{stats.passed}[/green]",
                f"[red]{stats.failed}[/red]",
                f"[{pass_rate_style}]{cat_pass_rate:.1f}%[/{pass_rate_style}]",
                f"{stats.avg_score:.3f}",
            )

        console.print(category_table)


def format_comparison(
    comparison: RunComparison,
    console: Console | None = None,
    show_flipped_limit: int = 10,
) -> None:
    """Format and display a RunComparison with Rich tables.

    Args:
        comparison: The RunComparison to display
        console: Optional Rich Console (creates default if None)
        show_flipped_limit: Maximum number of flipped cases to show (default 10)
    """
    if console is None:
        console = Console()

    # Header panel
    header_text = Text()
    header_text.append("Baseline: ", style="bold cyan")
    header_text.append(f"{comparison.baseline_run_id}\n", style="white")
    header_text.append("Comparison: ", style="bold cyan")
    header_text.append(f"{comparison.comparison_run_id}", style="white")

    console.print(Panel(header_text, title="Run Comparison", border_style="cyan"))

    # Overall changes table
    changes_table = Table(title="Overall Changes", show_header=True, header_style="bold magenta")
    changes_table.add_column("Metric", style="cyan")
    changes_table.add_column("Delta", justify="right")
    changes_table.add_column("Status", justify="center")

    # Pass rate delta with color coding
    pass_rate_delta = comparison.pass_rate_delta
    if pass_rate_delta > 0:
        pass_rate_style = "bold green"
        pass_rate_status = "✓ Improved"
        status_style = "green"
    elif pass_rate_delta < 0:
        pass_rate_style = "bold red"
        pass_rate_status = "✗ Regressed"
        status_style = "red"
    else:
        pass_rate_style = "white"
        pass_rate_status = "− Unchanged"
        status_style = "white"

    changes_table.add_row(
        "Pass Rate",
        f"[{pass_rate_style}]{pass_rate_delta:+.1f}%[/{pass_rate_style}]",
        f"[{status_style}]{pass_rate_status}[/{status_style}]",
    )

    # Score delta with color coding
    score_delta = comparison.avg_score_delta
    if score_delta > 0:
        score_style = "bold green"
        score_status = "✓ Improved"
        status_style = "green"
    elif score_delta < 0:
        score_style = "bold red"
        score_status = "✗ Regressed"
        status_style = "red"
    else:
        score_style = "white"
        score_status = "− Unchanged"
        status_style = "white"

    changes_table.add_row(
        "Avg Score",
        f"[{score_style}]{score_delta:+.3f}[/{score_style}]",
        f"[{status_style}]{score_status}[/{status_style}]",
    )

    # Statistical significance
    if comparison.is_significant:
        sig_style = "bold red"
        sig_text = f"YES (p={comparison.p_value:.4f})" if comparison.p_value is not None else "YES"
        sig_status = "⚠ SIGNIFICANT"
    else:
        sig_style = "green"
        sig_text = f"No (p={comparison.p_value:.4f})" if comparison.p_value is not None else "No"
        sig_status = "✓ Not significant"

    changes_table.add_row(
        "Significant?",
        f"[{sig_style}]{sig_text}[/{sig_style}]",
        f"[{sig_style}]{sig_status}[/{sig_style}]",
    )

    console.print(changes_table)
    console.print()

    # Category deltas table
    if comparison.category_deltas:
        category_table = Table(
            title="Changes by Category", show_header=True, header_style="bold magenta"
        )
        category_table.add_column("Category", style="cyan")
        category_table.add_column("Score Delta", justify="right")
        category_table.add_column("Status", justify="center")

        for category, delta in sorted(
            comparison.category_deltas.items(),
            key=lambda x: x[1],  # Sort by delta
        ):
            # Color code delta
            if delta > 0.05:  # >5% improvement
                delta_style = "bold green"
                status = "✓ Improved"
                status_style = "green"
            elif delta < -0.05:  # >5% regression
                delta_style = "bold red"
                status = "✗ Regressed"
                status_style = "red"
            else:
                delta_style = "white"
                status = "− Stable"
                status_style = "white"

            category_table.add_row(
                category.title(),
                f"[{delta_style}]{delta:+.3f}[/{delta_style}]",
                f"[{status_style}]{status}[/{status_style}]",
            )

        console.print(category_table)
        console.print()

    # Flipped cases
    if comparison.passed_to_failed or comparison.failed_to_passed:
        flipped_table = Table(
            title="Flipped Test Cases", show_header=True, header_style="bold magenta"
        )
        flipped_table.add_column("Direction", style="cyan")
        flipped_table.add_column("Count", justify="right")
        flipped_table.add_column("Examples (first few)", style="white")

        if comparison.passed_to_failed:
            examples = ", ".join(comparison.passed_to_failed[:show_flipped_limit])
            if len(comparison.passed_to_failed) > show_flipped_limit:
                examples += f" ... ({len(comparison.passed_to_failed) - show_flipped_limit} more)"

            flipped_table.add_row(
                "[red]Passed → Failed[/red]",
                f"[bold red]{len(comparison.passed_to_failed)}[/bold red]",
                examples,
            )

        if comparison.failed_to_passed:
            examples = ", ".join(comparison.failed_to_passed[:show_flipped_limit])
            if len(comparison.failed_to_passed) > show_flipped_limit:
                examples += f" ... ({len(comparison.failed_to_passed) - show_flipped_limit} more)"

            flipped_table.add_row(
                "[green]Failed → Passed[/green]",
                f"[bold green]{len(comparison.failed_to_passed)}[/bold green]",
                examples,
            )

        console.print(flipped_table)

    # Final verdict
    console.print()
    if comparison.is_significant:
        if pass_rate_delta < 0 or score_delta < 0:
            console.print(
                Panel(
                    "[bold red]⚠ REGRESSION DETECTED[/bold red]\n"
                    "Statistical significance test indicates a meaningful change.\n"
                    "Review the comparison details above.",
                    border_style="red",
                    title="Verdict",
                )
            )
        else:
            console.print(
                Panel(
                    "[bold green]✓ SIGNIFICANT IMPROVEMENT[/bold green]\n"
                    "Statistical significance test confirms meaningful improvement.\n"
                    "Great work!",
                    border_style="green",
                    title="Verdict",
                )
            )
    else:
        console.print(
            Panel(
                "[white]No significant change detected[/white]\n"
                "Differences are within normal statistical variation.",
                border_style="white",
                title="Verdict",
            )
        )


def format_run_list(
    summaries: list[RunSummary],
    console: Console | None = None,
    limit: int = 20,
) -> None:
    """Format and display a list of RunSummaries.

    Args:
        summaries: List of RunSummaries to display
        console: Optional Rich Console (creates default if None)
        limit: Maximum number of runs to show (default 20)
    """
    if console is None:
        console = Console()

    if not summaries:
        console.print("[yellow]No evaluation runs found[/yellow]")
        return

    table = Table(
        title=f"Recent Evaluation Runs (showing {min(len(summaries), limit)} of {len(summaries)})",
        show_header=True,
        header_style="bold magenta",
    )
    table.add_column("Run ID", style="cyan", no_wrap=True)
    table.add_column("Started At", style="white")
    table.add_column("Dataset", style="white")
    table.add_column("Total", justify="right")
    table.add_column("Passed", justify="right")
    table.add_column("Pass Rate", justify="right")
    table.add_column("Avg Score", justify="right")
    table.add_column("Cost", justify="right")

    for summary in summaries[:limit]:
        pass_rate = summary.pass_rate

        # Color code pass rate
        if pass_rate >= 90:
            pass_rate_style = "green"
        elif pass_rate >= 70:
            pass_rate_style = "yellow"
        else:
            pass_rate_style = "red"

        table.add_row(
            summary.run_id,
            summary.started_at.strftime("%Y-%m-%d %H:%M"),
            summary.dataset_version,
            str(summary.total_count),
            f"[green]{summary.passed_count}[/green]",
            f"[{pass_rate_style}]{pass_rate:.1f}%[/{pass_rate_style}]",
            f"{summary.avg_overall_score:.3f}",
            f"[cyan]${summary.total_cost_usd:.4f}[/cyan]",
        )

    console.print(table)

    if len(summaries) > limit:
        console.print(f"\n[dim]({len(summaries) - limit} more runs not shown)[/dim]")
