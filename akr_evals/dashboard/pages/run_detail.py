"""Run detail page showing detailed results for a selected run."""

import pandas as pd
import streamlit as st

from akr_evals.core.results import ResultsManager


def render() -> None:
    """Render the run detail page."""
    st.title("📊 Run Details")

    # Initialize results manager
    manager = ResultsManager()

    # Get list of runs for selection
    try:
        runs = manager.list_runs()
    except Exception as e:
        st.error(f"Failed to load runs: {e}")
        return

    if not runs:
        st.info("No evaluation runs found. Run `akr-evals run` to create your first evaluation.")
        return

    # Run selection dropdown
    run_options = {
        r.run_id: f"{r.run_id} ({r.dataset_version}, {r.started_at.strftime('%Y-%m-%d %H:%M')})"
        for r in runs
    }
    selected_run_id = st.selectbox(
        "Select Run",
        options=list(run_options.keys()),
        format_func=lambda x: run_options[x],
    )

    if not selected_run_id:
        return

    # Get selected run summary
    try:
        summary = manager.get_run(selected_run_id)
    except Exception as e:
        st.error(f"Failed to load run: {e}")
        return

    if not summary:
        st.error(f"Run not found: {selected_run_id}")
        return

    # Display run summary in cards
    st.subheader("Run Summary")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Pass Rate", f"{summary.pass_rate:.1f}%")
        st.metric("Total Tests", summary.total_count)

    with col2:
        st.metric("Passed", summary.passed_count, delta=None)
        st.metric("Failed", summary.failed_count, delta=None)

    with col3:
        st.metric("Avg Score", f"{summary.avg_overall_score:.3f}")
        st.metric("Total Cost", f"${summary.total_cost_usd:.4f}")

    with col4:
        st.metric("Dataset", summary.dataset_version)
        st.metric("Mode", summary.mock_mode)

    # Timestamps
    st.caption(f"Started: {summary.started_at.strftime('%Y-%m-%d %H:%M:%S')}")
    if summary.completed_at:
        duration = (summary.completed_at - summary.started_at).total_seconds()
        completed_str = summary.completed_at.strftime("%Y-%m-%d %H:%M:%S")
        duration_str = f"{int(duration // 60)}m {int(duration % 60)}s"
        st.caption(f"Completed: {completed_str} (Duration: {duration_str})")
    else:
        st.caption("Status: Running...")

    # Category breakdown bar chart
    st.subheader("Category Breakdown")

    category_data = []
    for category, stats in summary.by_category.items():
        pass_rate = (stats.passed / stats.total * 100) if stats.total > 0 else 0
        category_data.append(
            {
                "Category": category,
                "Pass Rate": pass_rate,
                "Total": stats.total,
                "Passed": stats.passed,
                "Failed": stats.failed,
                "Avg Score": stats.avg_score,
            }
        )

    category_df = pd.DataFrame(category_data)

    # Display metrics for each category
    cols = st.columns(len(category_data))
    for col, row in zip(cols, category_data, strict=False):
        with col:
            st.metric(
                row["Category"].title(),
                f"{row['Pass Rate']:.1f}%",
                delta=f"{row['Passed']}/{row['Total']}",
            )

    # Bar chart
    st.bar_chart(
        category_df.set_index("Category")["Pass Rate"],
        use_container_width=True,
    )

    # Score distribution histogram
    st.subheader("Score Distribution")

    # Get detailed results
    try:
        results = manager.get_results(run_id=selected_run_id, limit=1000)
    except Exception as e:
        st.error(f"Failed to load results: {e}")
        return

    if results:
        scores = [r.overall_score for r in results]
        score_df = pd.DataFrame({"Score": scores})

        # Histogram
        st.bar_chart(
            pd.cut(score_df["Score"], bins=10).value_counts().sort_index(),
            use_container_width=True,
        )

        # Score metrics
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Avg Accuracy", f"{summary.avg_accuracy:.3f}")
        with col2:
            st.metric("Avg Completeness", f"{summary.avg_completeness:.3f}")
        with col3:
            st.metric("Avg Helpfulness", f"{summary.avg_helpfulness:.3f}")

    # Failed test cases table
    st.subheader("Failed Test Cases")

    # Get failed results
    try:
        failed_results = manager.get_results(run_id=selected_run_id, passed=False, limit=100)
    except Exception as e:
        st.error(f"Failed to load failed results: {e}")
        return

    if not failed_results:
        st.success("No failed test cases! <�")
    else:
        failed_data = []
        for r in failed_results:
            # Get category from test case ID
            category = r.test_case_id.split("_")[0] if "_" in r.test_case_id else "unknown"

            accuracy = (
                f"{r.judge_score.accuracy_score:.3f}" if r.judge_score else "N/A"
            )
            completeness = (
                f"{r.judge_score.completeness_score:.3f}" if r.judge_score else "N/A"
            )
            helpfulness = (
                f"{r.judge_score.helpfulness_score:.3f}" if r.judge_score else "N/A"
            )

            failed_data.append(
                {
                    "Test ID": r.test_case_id,
                    "Category": category,
                    "Score": f"{r.overall_score:.3f}",
                    "Accuracy": accuracy,
                    "Completeness": completeness,
                    "Helpfulness": helpfulness,
                    "Route": r.akr_response.route,
                    "Latency (ms)": r.akr_response.latency_ms,
                }
            )

        failed_df = pd.DataFrame(failed_data)
        st.dataframe(failed_df, use_container_width=True, hide_index=True)

        # Show details for a selected test case
        if st.checkbox("Show detailed failure information"):
            selected_test_id = st.selectbox(
                "Select Test Case",
                options=[r.test_case_id for r in failed_results],
            )

            if selected_test_id:
                # Find the result
                selected_result = next(
                    (r for r in failed_results if r.test_case_id == selected_test_id), None
                )

                if selected_result:
                    st.write("**AKR Response:**")
                    st.text(selected_result.akr_response.answer)

                    if selected_result.judge_score:
                        st.write("**Judge Feedback:**")
                        acc_reason = selected_result.judge_score.accuracy_reasoning
                        comp_reason = selected_result.judge_score.completeness_reasoning
                        help_reason = selected_result.judge_score.helpfulness_reasoning
                        st.write(f"- Accuracy: {acc_reason}")
                        st.write(f"- Completeness: {comp_reason}")
                        st.write(f"- Helpfulness: {help_reason}")

                        if selected_result.judge_score.factual_errors:
                            st.write("**Factual Errors:**")
                            for error in selected_result.judge_score.factual_errors:
                                st.write(f"- {error}")

                        if selected_result.judge_score.missing_aspects:
                            st.write("**Missing Aspects:**")
                            for aspect in selected_result.judge_score.missing_aspects:
                                st.write(f"- {aspect}")
