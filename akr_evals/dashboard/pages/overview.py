"""Overview page showing recent runs and trends."""


import pandas as pd
import streamlit as st

from akr_evals.core.results import ResultsManager


def render() -> None:
    """Render the overview page."""
    st.title("=, AKR-Evals Overview")

    # Initialize results manager
    manager = ResultsManager()

    # Get recent runs
    try:
        runs = manager.list_runs()
    except Exception as e:
        st.error(f"Failed to load runs: {e}")
        return

    if not runs:
        st.info("No evaluation runs found. Run `akr-evals run` to create your first evaluation.")
        return

    # Quick stats cards
    st.subheader("Quick Stats")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Total Runs", len(runs))

    with col2:
        avg_pass_rate = sum(r.pass_rate for r in runs) / len(runs)
        st.metric("Avg Pass Rate", f"{avg_pass_rate:.1f}%")

    with col3:
        avg_score = sum(r.avg_overall_score for r in runs) / len(runs)
        st.metric("Avg Overall Score", f"{avg_score:.3f}")

    with col4:
        total_cost = sum(r.total_cost_usd for r in runs)
        st.metric("Total Cost", f"${total_cost:.2f}")

    # Pass rate trend chart
    st.subheader("Pass Rate Trend")

    # Convert to pandas for charting
    chart_data = pd.DataFrame(
        [
            {
                "run_id": r.run_id,
                "started_at": r.started_at,
                "pass_rate": r.pass_rate,
                "dataset": r.dataset_version,
            }
            for r in runs
        ]
    )

    # Line chart for pass rate over time
    if not chart_data.empty:
        st.line_chart(
            chart_data.set_index("started_at")["pass_rate"],
            use_container_width=True,
        )

    # Recent runs table
    st.subheader("Recent Runs")

    # Create table data
    table_data = []
    for r in runs[:20]:  # Show last 20 runs
        # Format timestamps
        started = r.started_at.strftime("%Y-%m-%d %H:%M:%S")
        completed = r.completed_at.strftime("%Y-%m-%d %H:%M:%S") if r.completed_at else "Running..."

        # Calculate duration
        if r.completed_at:
            duration = (r.completed_at - r.started_at).total_seconds()
            duration_str = f"{int(duration // 60)}m {int(duration % 60)}s"
        else:
            duration_str = "In progress"

        table_data.append(
            {
                "Run ID": r.run_id,
                "Dataset": r.dataset_version,
                "Mode": r.mock_mode,
                "Started": started,
                "Completed": completed,
                "Duration": duration_str,
                "Pass Rate": f"{r.pass_rate:.1f}%",
                "Score": f"{r.avg_overall_score:.3f}",
                "Cost": f"${r.total_cost_usd:.4f}",
                "Total": r.total_count,
                "Passed": r.passed_count,
                "Failed": r.failed_count,
            }
        )

    df = pd.DataFrame(table_data)
    st.dataframe(df, use_container_width=True, hide_index=True)

    # Category breakdown for latest run
    if runs:
        st.subheader("Latest Run Category Breakdown")
        latest_run = runs[0]

        # Create category stats data
        category_data = []
        for category, stats in latest_run.by_category.items():
            pass_rate = (stats.passed / stats.total * 100) if stats.total > 0 else 0
            category_data.append(
                {
                    "Category": category,
                    "Total": stats.total,
                    "Passed": stats.passed,
                    "Failed": stats.failed,
                    "Pass Rate": f"{pass_rate:.1f}%",
                    "Avg Score": f"{stats.avg_score:.3f}",
                }
            )

        category_df = pd.DataFrame(category_data)
        st.dataframe(category_df, use_container_width=True, hide_index=True)

        # Bar chart for category pass rates
        st.bar_chart(
            category_df.set_index("Category")["Pass Rate"].apply(lambda x: float(x.rstrip("%"))),
            use_container_width=True,
        )
