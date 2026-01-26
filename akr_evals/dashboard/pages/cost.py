"""Cost analysis page for tracking evaluation costs."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from akr_evals.core.results import ResultsManager


def render() -> None:
    """Render the cost analysis page."""
    st.title("💰 Cost Analysis")

    # Initialize results manager
    manager = ResultsManager()

    # Get runs
    try:
        runs = manager.list_runs()
    except Exception as e:
        st.error(f"Failed to load runs: {e}")
        return

    if not runs:
        st.info("No evaluation runs found. Run `akr-evals run` to create evaluations.")
        return

    # Overall cost metrics
    st.subheader("Overall Cost Metrics")

    col1, col2, col3, col4 = st.columns(4)

    total_cost = sum(r.total_cost_usd for r in runs)
    avg_cost = total_cost / len(runs) if runs else 0
    total_tests = sum(r.total_count for r in runs)
    avg_cost_per_test = total_cost / total_tests if total_tests > 0 else 0

    with col1:
        st.metric("Total Cost", f"${total_cost:.2f}")

    with col2:
        st.metric("Average Cost per Run", f"${avg_cost:.2f}")

    with col3:
        st.metric("Total Tests Evaluated", total_tests)

    with col4:
        st.metric("Avg Cost per Test", f"${avg_cost_per_test:.4f}")

    # Cost over time
    st.subheader("Cost Over Time")

    cost_data = pd.DataFrame(
        [
            {
                "run_id": r.run_id,
                "started_at": r.started_at,
                "total_cost": r.total_cost_usd,
                "dataset": r.dataset_version,
            }
            for r in runs
        ]
    )

    if not cost_data.empty:
        # Line chart with fixed height
        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=cost_data["started_at"],
                y=cost_data["total_cost"],
                mode="lines+markers",
                line=dict(color="#FFA726", width=3),
                marker=dict(size=8),
                hovertemplate="<b>%{x}</b><br>Cost: $%{y:.4f}<extra></extra>",
            )
        )
        fig.update_layout(
            height=400,
            xaxis_title="Time",
            yaxis_title="Total Cost ($)",
            template="plotly_dark",
            hovermode="x unified",
            margin=dict(l=0, r=0, t=10, b=0),
        )
        st.plotly_chart(
            fig,
            use_container_width=True,
            config={"displayModeBar": False, "staticPlot": False},
        )

    # Cost breakdown by run
    st.subheader("Cost Breakdown by Run")

    breakdown_data = []
    for r in runs[:20]:  # Show last 20 runs
        breakdown_data.append(
            {
                "Run ID": r.run_id,
                "Dataset": r.dataset_version,
                "Total Cost": f"${r.total_cost_usd:.4f}",
                "Tests": r.total_count,
                "Cost per Test": f"${r.total_cost_usd / r.total_count:.4f}"
                if r.total_count > 0
                else "$0.0000",
                "Started": r.started_at.strftime("%Y-%m-%d %H:%M"),
            }
        )

    breakdown_df = pd.DataFrame(breakdown_data)
    st.dataframe(breakdown_df, use_container_width=True, hide_index=True)

    # Cost vs quality scatter plot
    st.subheader("Cost vs Quality Analysis")

    scatter_data = pd.DataFrame(
        [
            {
                "Total Cost": r.total_cost_usd,
                "Pass Rate": r.pass_rate,
                "Avg Score": r.avg_overall_score,
                "run_id": r.run_id,
            }
            for r in runs
        ]
    )

    if not scatter_data.empty:
        # Create tabs for different views
        tab1, tab2 = st.tabs(["Cost vs Pass Rate", "Cost vs Avg Score"])

        with tab1:
            fig1 = go.Figure()
            fig1.add_trace(
                go.Scatter(
                    x=scatter_data["Total Cost"],
                    y=scatter_data["Pass Rate"],
                    mode="markers",
                    marker=dict(size=12, color="#42A5F5"),
                    text=scatter_data["run_id"],
                    hovertemplate="<b>%{text}</b><br>Cost: $%{x:.4f}<br>Pass Rate: %{y:.1f}%<extra></extra>",
                )
            )
            fig1.update_layout(
                height=400,
                xaxis_title="Total Cost ($)",
                yaxis_title="Pass Rate (%)",
                template="plotly_dark",
                margin=dict(l=0, r=0, t=10, b=0),
            )
            st.plotly_chart(
                fig1,
                use_container_width=True,
                config={"displayModeBar": False, "staticPlot": False},
            )

        with tab2:
            fig2 = go.Figure()
            fig2.add_trace(
                go.Scatter(
                    x=scatter_data["Total Cost"],
                    y=scatter_data["Avg Score"],
                    mode="markers",
                    marker=dict(size=12, color="#66BB6A"),
                    text=scatter_data["run_id"],
                    hovertemplate="<b>%{text}</b><br>Cost: $%{x:.4f}<br>Avg Score: %{y:.3f}<extra></extra>",
                )
            )
            fig2.update_layout(
                height=400,
                xaxis_title="Total Cost ($)",
                yaxis_title="Average Score",
                template="plotly_dark",
                margin=dict(l=0, r=0, t=10, b=0),
            )
            st.plotly_chart(
                fig2,
                use_container_width=True,
                config={"displayModeBar": False, "staticPlot": False},
            )

    # Cost efficiency analysis
    st.subheader("Cost Efficiency Analysis")

    efficiency_data = []
    for r in runs[:10]:  # Top 10 most recent
        efficiency = r.pass_rate / r.total_cost_usd if r.total_cost_usd > 0 else 0
        efficiency_data.append(
            {
                "Run ID": r.run_id,
                "Pass Rate": f"{r.pass_rate:.1f}%",
                "Total Cost": f"${r.total_cost_usd:.4f}",
                "Efficiency (Pass Rate / $)": f"{efficiency:.1f}",
            }
        )

    efficiency_df = pd.DataFrame(efficiency_data)
    st.dataframe(efficiency_df, use_container_width=True, hide_index=True)

    st.caption(
        "**Efficiency** is calculated as Pass Rate divided by Total Cost. "
        "Higher values indicate better cost efficiency."
    )
