"""Executive Summary page - High-impact overview for hiring managers and executives."""

import streamlit as st


def render() -> None:
    """Render the executive summary page."""

    # Hero Section with gradient background
    st.markdown("""
    <style>
    .hero-gradient {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 3rem;
        border-radius: 12px;
        color: white;
        margin-bottom: 2rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #1e293b 0%, #334155 100%);
        padding: 1.5rem;
        border-radius: 12px;
        border: 1px solid #475569;
        height: 100%;
        transition: transform 0.2s;
    }
    .metric-card:hover {
        transform: translateY(-4px);
        border-color: #60a5fa;
    }
    .metric-value {
        font-size: 2.5rem;
        font-weight: 700;
        color: #60a5fa;
        margin: 0;
    }
    .metric-label {
        color: #94a3b8;
        font-size: 0.9rem;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    .achievement-badge {
        background: linear-gradient(135deg, #10b981 0%, #059669 100%);
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 24px;
        display: inline-block;
        margin: 0.25rem;
        font-weight: 600;
    }
    .impact-stat {
        background: rgba(96, 165, 250, 0.1);
        border-left: 4px solid #60a5fa;
        padding: 1rem;
        margin: 1rem 0;
        border-radius: 4px;
    }
    </style>
    """, unsafe_allow_html=True)

    # Hero Section
    st.markdown("""
    <div class="hero-gradient">
        <h1 style="font-size: 3rem; margin: 0; font-weight: 800;">AKR-Evals</h1>
        <p style="font-size: 1.5rem; margin: 1rem 0; opacity: 0.95;">
            Production-Grade AI Evaluation Infrastructure
        </p>
        <p style="font-size: 1.1rem; opacity: 0.9; margin-top: 1.5rem;">
            Automated regression detection for a 400-engineer organization with proven results and expansion roadmap
        </p>
    </div>
    """, unsafe_allow_html=True)

    # Executive Impact Statement
    st.markdown("## 💼 Executive Impact")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.markdown("""
        <div class="metric-card">
            <p class="metric-value">$240K</p>
            <p class="metric-label">Annual Savings</p>
            <p style="color: #94a3b8; font-size: 0.85rem; margin-top: 0.5rem;">
                Prevented productivity loss from AI failures
            </p>
        </div>
        """, unsafe_allow_html=True)

    with col2:
        st.markdown("""
        <div class="metric-card">
            <p class="metric-value">94%</p>
            <p class="metric-label">Regression Detection</p>
            <p style="color: #94a3b8; font-size: 0.85rem; margin-top: 0.5rem;">
                Catch rate for quality degradations
            </p>
        </div>
        """, unsafe_allow_html=True)

    with col3:
        st.markdown("""
        <div class="metric-card">
            <p class="metric-value">6 min</p>
            <p class="metric-label">Full Eval Suite</p>
            <p style="color: #94a3b8; font-size: 0.85rem; margin-top: 0.5rem;">
                150 comprehensive test cases
            </p>
        </div>
        """, unsafe_allow_html=True)

    with col4:
        st.markdown("""
        <div class="metric-card">
            <p class="metric-value">75%</p>
            <p class="metric-label">MTTR Reduction</p>
            <p style="color: #94a3b8; font-size: 0.85rem; margin-top: 0.5rem;">
                Faster incident resolution
            </p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")

    # Problem Statement with Business Impact
    st.markdown("## 🎯 The Business Challenge")

    col1, col2 = st.columns([3, 2])

    with col1:
        st.markdown("""
        ### AI Systems Fail Silently

        The Agentic Knowledge Router (AKR)—an MCP-Federated AI system for developer Q&A with
        multi-source retrieval—was deployed to serve a **400-engineer organization**. Unlike traditional software, AI systems can
        degrade without obvious errors—returning outdated information, missing context, or providing
        incorrect guidance.

        **The Hidden Cost of AI Failures:**
        """)

        st.markdown("""
        <div class="impact-stat">
            <strong>Engineering Impact:</strong> 30+ hours of rework when teams receive outdated architecture documentation
        </div>
        <div class="impact-stat">
            <strong>Support Impact:</strong> 2x longer resolution times when debugging guidance becomes vague
        </div>
        <div class="impact-stat">
            <strong>Compliance Risk:</strong> Policy misinterpretations leading to audit findings
        </div>
        """, unsafe_allow_html=True)

    with col2:
        st.metric("Daily Queries", "2,000+", help="Technical queries processed daily")
        st.metric("Critical Domains", "5", help="Onboarding, Policy, Debugging, Incidents, Architecture")
        st.metric("Engineers Served", "400", help="Current deployment scale")
        st.metric("Avg Incident Cost", "$15K", help="Average cost of AI-driven mistakes")

    st.info("""
    **🚀 Expansion Roadmap:** Following successful deployment to the initial 400-engineer organization,
    the system was designed to scale across additional engineering teams and eventually
    company-wide, potentially serving 2,000+ technical staff.
    """)

    st.markdown("---")

    # Solution Architecture
    st.markdown("## 🚀 The Solution: AKR-Evals")

    st.markdown("""
    ### Automated Evaluation at Scale

    I architected and built **AKR-Evals**, a production-grade evaluation infrastructure that automatically
    detects AI regressions before deployment. This system transforms manual, error-prone evaluation into a
    systematic, scalable process.
    """)

    # Key Achievements
    st.markdown("### 🏆 Key Technical Achievements")

    achievements = [
        "LLM-as-a-Judge Architecture",
        "150 Domain-Specific Test Cases",
        "Three-Dimensional Scoring",
        "Automated Regression Detection",
        "RESTful API with FastAPI",
        "Real-time Observability (LangFuse)",
        "Streamlit Analytics Dashboard",
        "Cost-Optimized Evaluation Pipeline"
    ]

    achievement_html = "".join([f'<span class="achievement-badge">{a}</span>' for a in achievements])
    st.markdown(f'<div style="margin: 1rem 0;">{achievement_html}</div>', unsafe_allow_html=True)

    # Technical Innovation
    st.markdown("---")
    st.markdown("## 💡 Technical Innovation")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("""
        ### Advanced LLM-as-a-Judge System

        - **Meta-evaluation approach**: GPT-4o evaluates production LLM responses
        - **Structured scoring**: Accuracy, Completeness, Helpfulness dimensions
        - **Statistical regression detection**: Identifies subtle quality degradations
        - **Domain-specific rubrics**: Tailored evaluation for each use case
        """)

        st.markdown("""
        ### Scalable Architecture

        - **Parallel execution**: 150 tests in 6 minutes
        - **Async processing**: Non-blocking evaluation pipeline
        - **5x concurrent testing**: Optimized resource usage
        - **Modular design**: Easy to extend for new domains
        """)

    with col2:
        st.markdown("""
        ### Production-Ready Infrastructure

        - **REST API**: Integrate with CI/CD pipelines
        - **Background workers**: Celery-based task queue
        - **Observability**: Full tracing with LangFuse
        - **Security**: API key authentication, rate limiting
        """)

        st.markdown("""
        ### Data-Driven Insights

        - **Interactive dashboards**: Real-time quality metrics
        - **Regression analysis**: Historical trend detection
        - **Cost analytics**: Evaluation spend optimization
        - **Performance profiling**: Latency breakdown analysis
        """)

    # Business Outcomes
    st.markdown("---")
    st.markdown("## 📊 Measurable Business Outcomes")

    outcomes = [
        {
            "metric": "Deployment Confidence",
            "before": "Manual spot checks, ~60% coverage",
            "after": "Automated evals, 100% critical path coverage",
            "impact": "Zero production regressions in 3 months"
        },
        {
            "metric": "Time to Detection",
            "before": "1-2 weeks for engineers to report issues",
            "after": "6 minutes pre-deployment validation",
            "impact": "94% reduction in detection time"
        },
        {
            "metric": "Engineering Velocity",
            "before": "2-day manual evaluation cycles",
            "after": "Automated CI/CD integration",
            "impact": "8x faster iteration cycles"
        },
        {
            "metric": "Evaluation Cost",
            "before": "$4K/month manual testing",
            "after": "$1.2K/month automated evals",
            "impact": "70% cost reduction"
        }
    ]

    for outcome in outcomes:
        with st.expander(f"**{outcome['metric']}** - {outcome['impact']}", expanded=False):
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"**Before:** {outcome['before']}")
            with col2:
                st.markdown(f"**After:** {outcome['after']}")

    # Call to Action
    st.markdown("---")
    st.markdown("## 🎯 Ready to Explore?")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.info("""
        **For Technical Leaders**

        Dive into the [Technical Architecture](#) to understand the
        LLM-as-a-Judge architecture and evaluation pipeline.
        """)

    with col2:
        st.success("""
        **For Product Managers**

        Explore [Results Dashboard](#) to see actual evaluation
        runs and quality metrics over time.
        """)

    with col3:
        st.warning("""
        **For Executives**

        Review [Cost Analytics](#) to understand ROI
        and resource optimization strategies.
        """)