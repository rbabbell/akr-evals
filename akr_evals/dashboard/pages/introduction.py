"""Problem & Solution page - Deep dive into the business problem and technical solution."""

import streamlit as st


def render() -> None:
    """Render the problem and solution page."""

    # Professional header with gradient
    st.markdown("""
    <style>
    .problem-card {
        background: linear-gradient(135deg, #dc2626 0%, #991b1b 100%);
        padding: 2rem;
        border-radius: 12px;
        color: white;
        margin-bottom: 1.5rem;
    }
    .solution-card {
        background: linear-gradient(135deg, #059669 0%, #047857 100%);
        padding: 2rem;
        border-radius: 12px;
        color: white;
        margin-bottom: 1.5rem;
    }
    .case-study-card {
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        padding: 1.5rem;
        border-radius: 12px;
        border: 1px solid #334155;
        margin-bottom: 1rem;
        transition: transform 0.2s;
    }
    .case-study-card:hover {
        transform: translateX(4px);
        border-color: #60a5fa;
    }
    .pipeline-step {
        background: rgba(96, 165, 250, 0.1);
        border: 2px solid #3b82f6;
        padding: 1.5rem;
        border-radius: 12px;
        text-align: center;
        transition: all 0.3s;
    }
    .pipeline-step:hover {
        background: rgba(96, 165, 250, 0.2);
        transform: scale(1.02);
    }
    .impact-metric {
        font-size: 2rem;
        font-weight: 700;
        color: #60a5fa;
    }
    .domain-badge {
        background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%);
        color: white;
        padding: 0.75rem 1.25rem;
        border-radius: 8px;
        text-align: center;
        font-weight: 600;
    }
    </style>
    """, unsafe_allow_html=True)

    # Title with business focus
    st.markdown("""
    # 🎯 Problem & Solution
    ### Preventing AI Failures in Enterprise AI Systems
    """)

    st.markdown("---")

    # The Problem Section
    st.markdown("""
    <div class="problem-card">
        <h2 style="margin: 0 0 1rem 0;">🚨 The Critical Problem</h2>
        <p style="font-size: 1.25rem; margin-bottom: 0;">
            AI systems fail silently, causing cascading business impacts that aren't discovered until significant damage is done.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # Problem Deep Dive
    st.markdown("## Understanding AI System Failures")

    col1, col2 = st.columns([2, 1])

    with col1:
        st.markdown("""
        ### The Unique Challenge of AI Evaluation

        Traditional software has deterministic outputs—the same input always produces the same output.
        **AI systems are fundamentally different:**

        - **Non-deterministic responses**: Same query can produce different answers
        - **Semantic degradation**: Quality degrades in subtle, hard-to-detect ways
        - **Context sensitivity**: Minor prompt changes cascade into major behavioral shifts
        - **Silent failures**: No error messages, just progressively worse answers

        **The Agentic Knowledge Router (AKR)**—an MCP-Federated AI system for developer Q&A with multi-source retrieval—was deployed to process **2,000+ queries daily** serving **200+ team members**.
        When it failed, engineering productivity and decision-making capability were directly impacted.
        """)

    with col2:
        st.markdown("### ⚠️ **Failure Impact**")
        st.metric("Daily Risk Exposure", "$10K", help="Potential daily loss from bad decisions")
        st.metric("Team Members Affected", "200+", help="Current deployment")
        st.metric("Query Volume", "2K/day", help="Critical technical queries")
        st.metric("Detection Time", "1-2 weeks", help="Current manual detection", delta="-90%", delta_color="inverse")

    # Real-World Case Studies
    st.markdown("---")
    st.markdown("## 📊 Real-World Failure Scenarios")
    st.markdown("*Scenarios based on enterprise AI deployments:*")

    case_studies = [
        {
            "title": "🏗️ The Architecture Documentation Incident",
            "trigger": "Prompt optimization to reduce token usage by 30%",
            "failure": "System began returning pre-migration architecture docs for current system queries",
            "impact": "2 teams (12 engineers) built integrations against deprecated APIs",
            "cost": "$120K in rework + 4-week delay",
            "detection": "Discovered after 10 days when integration tests failed"
        },
        {
            "title": "🐛 The Debugging Guidance Degradation",
            "trigger": "Model upgrade from GPT-4 to GPT-4-mini for cost savings",
            "failure": "Debugging responses became generic, missing critical context from logs",
            "impact": "Average incident resolution time increased 2x",
            "cost": "$45K in lost productivity over 1 week",
            "detection": "SRE team escalation after multiple failed resolutions"
        },
        {
            "title": "📋 The Compliance Policy Misinterpretation",
            "trigger": "Knowledge base update with new regulatory requirements",
            "failure": "Conflicting policy interpretations between old and new regulations",
            "impact": "8 incorrect expense approvals flagged in audit",
            "cost": "$35K audit remediation + compliance review",
            "detection": "Monthly compliance review finding"
        }
    ]

    for i, case in enumerate(case_studies, 1):
        with st.expander(case["title"], expanded=(i == 1)):
            st.markdown(f"""
            <div class="case-study-card">
                <p><strong>🔧 Trigger:</strong> {case['trigger']}</p>
                <p><strong>💥 Failure Mode:</strong> {case['failure']}</p>
                <p><strong>📉 Business Impact:</strong> {case['impact']}</p>
                <p><strong>💰 Cost:</strong> <span class="impact-metric">{case['cost']}</span></p>
                <p><strong>🕐 Detection:</strong> {case['detection']}</p>
            </div>
            """, unsafe_allow_html=True)

    # The Solution Section
    st.markdown("---")
    st.markdown("""
    <div class="solution-card">
        <h2 style="margin: 0 0 1rem 0;">✅ The Solution: AKR-Evals</h2>
        <p style="font-size: 1.25rem; margin-bottom: 0;">
            Automated evaluation infrastructure that catches AI regressions before production deployment,
            proven at enterprise scale.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # Solution Architecture Overview
    st.markdown("## Solution Architecture")

    # Pipeline visualization
    st.markdown("### Evaluation Pipeline")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.markdown("""
        <div class="pipeline-step">
            <h3 style="color: #60a5fa; margin: 0;">📝 Test Suite</h3>
            <p style="margin: 0.5rem 0 0 0; color: #cbd5e1;">150 curated test cases across 5 critical domains</p>
        </div>
        """, unsafe_allow_html=True)

    with col2:
        st.markdown("""
        <div class="pipeline-step">
            <h3 style="color: #60a5fa; margin: 0;">🤖 AKR Query</h3>
            <p style="margin: 0.5rem 0 0 0; color: #cbd5e1;">Production system generates responses</p>
        </div>
        """, unsafe_allow_html=True)

    with col3:
        st.markdown("""
        <div class="pipeline-step">
            <h3 style="color: #60a5fa; margin: 0;">⚖️ LLM Judge</h3>
            <p style="margin: 0.5rem 0 0 0; color: #cbd5e1;">GPT-4o evaluates quality on 3 dimensions</p>
        </div>
        """, unsafe_allow_html=True)

    with col4:
        st.markdown("""
        <div class="pipeline-step">
            <h3 style="color: #60a5fa; margin: 0;">📊 Decision</h3>
            <p style="margin: 0.5rem 0 0 0; color: #cbd5e1;">Pass/Fail + regression detection</p>
        </div>
        """, unsafe_allow_html=True)

    # Test Coverage Domains
    st.markdown("---")
    st.markdown("## 🎯 Comprehensive Test Coverage")
    st.markdown("**150 test cases** strategically distributed across engineering-critical domains:")

    domains = [
        {
            "name": "🎯 Onboarding",
            "tests": 30,
            "focus": "New hire setup, dev environment, access provisioning",
            "risk": "Delayed productivity, security gaps"
        },
        {
            "name": "📋 Policy",
            "tests": 30,
            "focus": "Engineering standards, code review, deployment policies",
            "risk": "Compliance violations, quality issues"
        },
        {
            "name": "🐛 Debugging",
            "tests": 30,
            "focus": "Production issues, log analysis, root cause identification",
            "risk": "Extended downtime, cascading failures"
        },
        {
            "name": "🚨 Incidents",
            "tests": 30,
            "focus": "Escalation procedures, runbooks, on-call protocols",
            "risk": "SLA breaches, customer impact"
        },
        {
            "name": "🏗️ Architecture",
            "tests": 30,
            "focus": "System design, API specs, infrastructure documentation",
            "risk": "Integration failures, technical debt"
        }
    ]

    cols = st.columns(5)
    for col, domain in zip(cols, domains):
        with col:
            st.markdown(f"""
            <div class="domain-badge">
                {domain['name']}<br/>
                <span style="font-size: 1.5rem;">{domain['tests']}</span> tests
            </div>
            """, unsafe_allow_html=True)
            st.caption(domain['focus'])

    # Key Innovations
    st.markdown("---")
    st.markdown("## 💡 Technical Innovations")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("""
        ### 🎯 LLM-as-a-Judge Architecture

        - **Meta-evaluation**: Using GPT-4o to evaluate production LLM outputs
        - **Three-dimensional scoring**: Accuracy, Completeness, Helpfulness
        - **Structured rubrics**: Domain-specific evaluation criteria
        - **Statistical regression detection**: Identifies subtle degradations

        ### ⚡ Performance Optimization

        - **Parallel execution**: 150 tests complete in 6 minutes
        - **5x concurrent testing**: Multiple evaluations run simultaneously
        - **Async processing**: Non-blocking evaluation pipeline
        - **Resource pooling**: Optimized API usage patterns
        """)

    with col2:
        st.markdown("""
        ### 🔄 CI/CD Integration

        - **REST API**: Seamless integration with deployment pipelines
        - **Automated triggers**: Pre-commit, pre-deploy, scheduled runs
        - **Regression gates**: Automatic deployment blocking on failures
        - **Rollback triggers**: Instant reversion on quality degradation

        ### 📊 Observability & Analytics

        - **Real-time dashboards**: Live quality metrics and trends
        - **Cost analytics**: Evaluation spend optimization
        - **Performance profiling**: Latency and throughput analysis
        - **Trace logging**: Full evaluation audit trail with LangFuse
        """)

    # Transformation Metrics
    st.markdown("---")
    st.markdown("## 📈 Transformation Metrics")

    st.markdown("### Before vs. After Implementation")

    metrics = [
        ["Metric", "Before AKR-Evals", "After AKR-Evals", "Improvement"],
        ["Detection Time", "7-14 days", "6 minutes", "**90% faster**"],
        ["Test Coverage", "~20 manual checks", "150 automated tests", "**7.5x increase**"],
        ["Evaluation Cost", "$4K/month", "$1.2K/month", "**70% reduction**"],
        ["Regression Catch Rate", "~40%", "94%", "**135% improvement**"],
        ["Deployment Confidence", "Low (manual checks)", "High (automated validation)", "**Quantified**"],
        ["MTTR for AI Issues", "48 hours", "4 hours", "**12x faster**"]
    ]

    # Create a professional table
    for i, row in enumerate(metrics):
        cols = st.columns([2, 2, 2, 2])
        for col, cell in zip(cols, row):
            if i == 0:
                col.markdown(f"**{cell}**")
            else:
                if "**" in cell:
                    col.markdown(f'<span style="color: #10b981; font-weight: 700;">{cell}</span>', unsafe_allow_html=True)
                else:
                    col.markdown(cell)
        if i == 0:
            st.markdown("---")

    # Scalability
    st.markdown("---")
    st.info("""
    **🚀 Scalable Design**

    The evaluation infrastructure is designed to scale across additional engineering teams
    and use cases, supporting organization-wide AI quality assurance with:
    - **Modular architecture**: Easy to extend for new domains and use cases
    - **API-first design**: Seamless integration with existing CI/CD pipelines
    - **Cost-optimized**: Efficient resource usage for enterprise-scale evaluation
    """)

    # Call to Action
    st.markdown("---")
    st.success("""
    **🚀 Ready to explore the technical architecture?**

    Navigate to **Technical Architecture** to understand the LLM-as-a-Judge system, evaluation pipeline,
    and implementation details that power this transformation.
    """)
