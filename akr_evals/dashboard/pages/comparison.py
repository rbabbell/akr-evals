"""Comparison page for side-by-side run analysis."""

import pandas as pd
import streamlit as st

from akr_evals.core.comparison import ComparisonEngine
from akr_evals.core.results import ResultsManager


def render() -> None:
    """Render the comparison page."""
    st.title("🔄 Run Comparison")

    # Initialize managers
    results_manager = ResultsManager()
    comparison_engine = ComparisonEngine()

    # Get list of runs for selection
    try:
        runs = results_manager.list_runs()
    except Exception as e:
        st.error(f"Failed to load runs: {e}")
        return

    if not runs:
        st.info("No evaluation runs found. Run `akr-evals run` to create evaluations.")
        return

    if len(runs) < 2:
        st.info("At least 2 runs are needed for comparison. Please run more evaluations.")
        return

    # Run selection
    st.subheader("Select Runs to Compare")

    col1, col2 = st.columns(2)

    with col1:
        run_options = {
            r.run_id: f"{r.run_id} ({r.dataset_version}, {r.pass_rate:.1f}%)"
            for r in runs
        }
        baseline_run_id = st.selectbox(
            "Baseline Run",
            options=list(run_options.keys()),
            format_func=lambda x: run_options[x],
            key="baseline_select",
        )

    with col2:
        comparison_run_id = st.selectbox(
            "Comparison Run",
            options=list(run_options.keys()),
            format_func=lambda x: run_options[x],
            key="comparison_select",
        )

    if not baseline_run_id or not comparison_run_id:
        return

    if baseline_run_id == comparison_run_id:
        st.warning("Please select two different runs to compare.")
        return

    # Run comparison
    try:
        comparison = comparison_engine.compare(baseline_run_id, comparison_run_id)
    except Exception as e:
        st.error(f"Failed to compare runs: {e}")
        return

    # Display comparison metrics
    st.subheader("Comparison Summary")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        delta_color = "off" if comparison.pass_rate_delta == 0 else "normal"
        st.metric(
            "Pass Rate Change",
            f"{comparison.pass_rate_delta:+.1f}%",
            delta=f"{comparison.pass_rate_delta:+.1f}%",
            delta_color=delta_color,
        )

    with col2:
        delta_color = "off" if comparison.avg_score_delta == 0 else "normal"
        st.metric(
            "Avg Score Change",
            f"{comparison.avg_score_delta:+.3f}",
            delta=f"{comparison.avg_score_delta:+.3f}",
            delta_color=delta_color,
        )

    with col3:
        significance_text = "Yes" if comparison.is_significant else "No"
        st.metric("Statistically Significant", significance_text)

    with col4:
        if comparison.p_value is not None:
            st.metric("P-Value", f"{comparison.p_value:.4f}")
        else:
            st.metric("P-Value", "N/A")

    # Highlight regressions
    if comparison.is_significant:
        if comparison.pass_rate_delta < 0 or comparison.avg_score_delta < 0:
            st.error(
                f"� **Regression Detected!** "
                f"Pass rate changed by {comparison.pass_rate_delta:+.1f}% "
                f"and average score changed by {comparison.avg_score_delta:+.3f}."
            )
        else:
            st.success(
                f" **Improvement Detected!** "
                f"Pass rate changed by {comparison.pass_rate_delta:+.1f}% "
                f"and average score changed by {comparison.avg_score_delta:+.3f}."
            )

    # Side-by-side category comparison
    st.subheader("Category Comparison")

    if comparison.category_deltas:
        # Create DataFrame for visualization
        category_data = []
        for category, delta in comparison.category_deltas.items():
            category_data.append({"Category": category, "Score Delta": delta})

        category_df = pd.DataFrame(category_data)

        # Display as bar chart
        st.bar_chart(
            category_df.set_index("Category")["Score Delta"],
            use_container_width=True,
        )

        # Display as table
        category_df["Score Delta"] = category_df["Score Delta"].apply(lambda x: f"{x:+.3f}")
        st.dataframe(category_df, use_container_width=True, hide_index=True)
    else:
        st.info("No category deltas available.")

    # Flipped test cases
    st.subheader("Flipped Test Cases")

    col1, col2 = st.columns(2)

    with col1:
        st.write(f"**Passed � Failed ({len(comparison.passed_to_failed)})**")
        if comparison.passed_to_failed:
            for test_id in comparison.passed_to_failed[:10]:
                st.text(f"L {test_id}")
            if len(comparison.passed_to_failed) > 10:
                st.caption(f"... and {len(comparison.passed_to_failed) - 10} more")
        else:
            st.success("No regressions!")

    with col2:
        st.write(f"**Failed � Passed ({len(comparison.failed_to_passed)})**")
        if comparison.failed_to_passed:
            for test_id in comparison.failed_to_passed[:10]:
                st.text(f" {test_id}")
            if len(comparison.failed_to_passed) > 10:
                st.caption(f"... and {len(comparison.failed_to_passed) - 10} more")
        else:
            st.info("No improvements.")
