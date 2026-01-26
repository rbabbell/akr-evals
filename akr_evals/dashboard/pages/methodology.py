"""Technical Architecture page - Deep technical dive into the evaluation system."""

import streamlit as st


def render() -> None:
    """Render the technical architecture page."""

    # Professional styling
    st.markdown("""
    <style>
    .architecture-header {
        background: linear-gradient(135deg, #3b82f6 0%, #8b5cf6 100%);
        padding: 2.5rem;
        border-radius: 12px;
        color: white;
        margin-bottom: 2rem;
    }
    .tech-card {
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        padding: 1.5rem;
        border-radius: 12px;
        border: 1px solid #334155;
        height: 100%;
        transition: all 0.3s;
    }
    .tech-card:hover {
        border-color: #60a5fa;
        transform: translateY(-2px);
    }
    .dimension-card {
        background: rgba(96, 165, 250, 0.05);
        border-left: 4px solid #60a5fa;
        padding: 1.5rem;
        border-radius: 8px;
        margin: 1rem 0;
    }
    .code-highlight {
        background: #0f172a;
        border: 1px solid #3b82f6;
        border-radius: 8px;
        padding: 1rem;
    }
    </style>
    """, unsafe_allow_html=True)

    # Professional header
    st.markdown("""
    <div class="architecture-header">
        <h1 style="margin: 0; font-size: 2.5rem;">🏗️ Technical Architecture</h1>
        <p style="font-size: 1.2rem; margin: 1rem 0 0 0; opacity: 0.95;">
            Deep dive into the LLM-as-a-Judge evaluation system powering automated quality evals
        </p>
    </div>
    """, unsafe_allow_html=True)

    # Executive Technical Summary
    st.markdown("## 📋 Executive Technical Summary")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("""
        <div class="tech-card">
            <h3 style="color: #60a5fa; margin: 0 0 1rem 0;">Core Technology</h3>
            <ul style="color: #cbd5e1; margin: 0;">
                <li>LLM-as-a-Judge architecture</li>
                <li>GPT-4o meta-evaluation</li>
                <li>Structured output schemas</li>
                <li>Statistical regression detection</li>
            </ul>
        </div>
        """, unsafe_allow_html=True)

    with col2:
        st.markdown("""
        <div class="tech-card">
            <h3 style="color: #60a5fa; margin: 0 0 1rem 0;">Scale & Performance</h3>
            <ul style="color: #cbd5e1; margin: 0;">
                <li>150 test cases in 6 minutes</li>
                <li>Parallel async execution</li>
                <li>5x concurrent evaluation</li>
                <li>Sub-100ms API latency</li>
            </ul>
        </div>
        """, unsafe_allow_html=True)

    with col3:
        st.markdown("""
        <div class="tech-card">
            <h3 style="color: #60a5fa; margin: 0 0 1rem 0;">Infrastructure</h3>
            <ul style="color: #cbd5e1; margin: 0;">
                <li>FastAPI REST endpoints</li>
                <li>Celery task queue</li>
                <li>LangFuse observability</li>
                <li>PostgreSQL persistence</li>
            </ul>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")

    # Core Innovation
    st.markdown("## 💡 Core Innovation: LLM-as-a-Judge")

    st.markdown("""
    ### The Meta-Evaluation Paradigm

    Traditional evaluation requires human evaluators to manually assess AI outputs—expensive, slow, and inconsistent.
    **AKR-Evals inverts this model** by using a superior LLM (GPT-4o) to evaluate production LLM responses.

    This creates a **scalable evaluation layer** that can:
    - Evaluate hundreds of test cases in minutes
    - Maintain consistent evaluation criteria
    - Detect subtle semantic degradations
    - Provide detailed failure analysis
    """)

    st.markdown("---")

    # Detailed Pipeline Architecture
    st.markdown("## 🔄 Evaluation Pipeline Architecture")

    st.markdown("### Four-Stage Processing Pipeline")

    # Create visual pipeline with better styling
    col1, arrow1, col2, arrow2, col3, arrow3, col4 = st.columns([3, 1, 3, 1, 4, 1, 3])

    with col1:
        st.markdown("""
        <div class="tech-card">
            <div style='text-align: center; font-weight: bold; margin-bottom: 10px; color: #60a5fa;'>📝 Stage 1: Test Case</div>
            <div style='font-size: 0.85em; color: #94a3b8;'>
                • Query question<br/>
                • Expected route<br/>
                • Reference answer<br/>
                • Domain & difficulty<br/>
                • Evaluation rubric
            </div>
        </div>
        """, unsafe_allow_html=True)

    with arrow1:
        st.markdown("<div style='text-align: center; padding-top: 40px; font-size: 1.5em; color: #60a5fa;'>→</div>", unsafe_allow_html=True)

    with col2:
        st.markdown("""
        <div class="tech-card">
            <div style='text-align: center; font-weight: bold; margin-bottom: 10px; color: #60a5fa;'>🤖 Stage 2: AKR System</div>
            <div style='font-size: 0.85em; color: #94a3b8;'>
                • Route selection<br/>
                • Answer generation<br/>
                • Source retrieval<br/>
                • Confidence scoring<br/>
                • Latency tracking
            </div>
        </div>
        """, unsafe_allow_html=True)

    with arrow2:
        st.markdown("<div style='text-align: center; padding-top: 40px; font-size: 1.5em; color: #60a5fa;'>→</div>", unsafe_allow_html=True)

    with col3:
        st.markdown("""
        <div class="tech-card" style="border: 2px solid #60a5fa;">
            <div style='text-align: center; font-weight: bold; font-size: 1.1em; margin-bottom: 15px; color: #60a5fa;'>
                ⚖️ Stage 3: LLM Judge
            </div>
            <div style='background-color: #0f172a; padding: 10px; border-radius: 6px; margin-bottom: 8px;'>
                <div style='font-weight: 600; color: #10b981;'>Accuracy</div>
                <div style='font-size: 0.8em; color: #94a3b8;'>0.0-1.0 continuous</div>
            </div>
            <div style='background-color: #0f172a; padding: 10px; border-radius: 6px; margin-bottom: 8px;'>
                <div style='font-weight: 600; color: #10b981;'>Completeness</div>
                <div style='font-size: 0.8em; color: #94a3b8;'>0.0-1.0 continuous</div>
            </div>
            <div style='background-color: #0f172a; padding: 10px; border-radius: 6px;'>
                <div style='font-weight: 600; color: #10b981;'>Helpfulness</div>
                <div style='font-size: 0.8em; color: #94a3b8;'>0.0-1.0 continuous</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    with arrow3:
        st.markdown("<div style='text-align: center; padding-top: 40px; font-size: 1.5em; color: #60a5fa;'>→</div>", unsafe_allow_html=True)

    with col4:
        st.markdown("""
        <div class="tech-card">
            <div style='text-align: center; font-weight: bold; margin-bottom: 10px; color: #60a5fa;'>✅ Stage 4: Decision</div>
            <div style='font-size: 0.85em; color: #94a3b8;'>
                • Overall score (avg)<br/>
                • Pass threshold: ≥0.70<br/>
                • Regression detection<br/>
                • Deployment gate<br/>
                • Alert triggers
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")

    # Three-Dimensional Evaluation
    st.header("Three-Dimensional LLM-as-a-Judge")

    st.markdown("""
    The evaluation system assesses AKR responses across three independent dimensions. Each dimension
    is evaluated by a specialized GPT-4o judge with a focused rubric.
    """)

    st.markdown("---")

    # How the Judge Works
    st.subheader("How the LLM Judge Performs Evaluation")

    st.markdown("""
    The judge evaluates **all three dimensions in a single API call** for efficiency and consistency.
    Here's exactly what happens:
    """)

    # Visual flow
    judge_col1, judge_arrow1, judge_col2, judge_arrow2, judge_col3 = st.columns([3, 1, 3, 1, 3])

    with judge_col1:
        st.markdown("""
        <div style='background-color: #1e293b; padding: 15px; border-radius: 8px; border: 2px solid #10b981;'>
            <div style='text-align: center; font-weight: bold; margin-bottom: 10px; color: #10b981;'>📥 Judge Inputs</div>
            <div style='font-size: 0.85em; color: #94a3b8;'>
                <strong>From Test Case:</strong><br/>
                • Question<br/>
                • Category & difficulty<br/>
                • Reference answer<br/>
                • Expected route<br/><br/>
                <strong>From AKR Response:</strong><br/>
                • Actual answer<br/>
                • Route taken<br/>
                • Confidence & sources
            </div>
        </div>
        """, unsafe_allow_html=True)

    with judge_arrow1:
        st.markdown("<div style='text-align: center; padding-top: 60px; font-size: 1.5em;'>→</div>", unsafe_allow_html=True)

    with judge_col2:
        st.markdown("""
        <div style='background-color: #1e293b; padding: 15px; border-radius: 8px; border: 2px solid #3b82f6;'>
            <div style='text-align: center; font-weight: bold; margin-bottom: 10px; color: #3b82f6;'>🤖 GPT-4o Judge</div>
            <div style='font-size: 0.85em; color: #94a3b8;'>
                <strong>Compares:</strong><br/>
                AKR Answer ↔️ Reference Answer<br/><br/>
                <strong>Evaluates:</strong><br/>
                • Accuracy<br/>
                • Completeness<br/>
                • Helpfulness<br/><br/>
                <em>Single combined evaluation</em>
            </div>
        </div>
        """, unsafe_allow_html=True)

    with judge_arrow2:
        st.markdown("<div style='text-align: center; padding-top: 60px; font-size: 1.5em;'>→</div>", unsafe_allow_html=True)

    with judge_col3:
        st.markdown("""
        <div style='background-color: #1e293b; padding: 15px; border-radius: 8px; border: 2px solid #10b981;'>
            <div style='text-align: center; font-weight: bold; margin-bottom: 10px; color: #10b981;'>📤 Structured Output</div>
            <div style='font-size: 0.85em; color: #94a3b8;'>
                • 3 scores (0.0-1.0)<br/>
                • 3 reasoning texts<br/>
                • Factual errors list<br/>
                • Missing aspects list<br/><br/>
                <em>Enforced by schema</em>
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.info("""
    **Key insight:** The judge receives BOTH the reference answer (gold standard) and the AKR response,
    then compares them across three dimensions. This comparison-based evaluation is more reliable than
    absolute scoring because it anchors judgments to known-good responses.
    """)

    # Evaluator details
    eval_col1, eval_col2, eval_col3 = st.columns(3)

    with eval_col1:
        st.subheader("1️⃣ Accuracy Evaluator")
        st.markdown("""
        **Focus:** Factual correctness of the response

        The judge compares the AKR response against the reference answer to assess factual accuracy.
        """)

        st.markdown("""
        **Evaluation criteria:**
        """)
        st.markdown("""
        - Does the AKR response contain factually correct information?
        - Does it align with the facts in the reference answer?
        - Are there any hallucinations or incorrect claims?
        - Is the technical terminology used correctly?
        """)

        st.markdown("""
        ---
        **Scoring scale (0.0-1.0 continuous):**
        - **0.0-0.3:** Major factual errors or hallucinations
        - **0.4-0.6:** Partially correct with some inaccuracies
        - **0.7-0.8:** Mostly accurate with minor issues
        - **0.9-1.0:** Completely accurate and aligned with ground truth
        """)

    with eval_col2:
        st.subheader("2️⃣ Completeness Evaluator")
        st.markdown("""
        **Focus:** Coverage of all relevant aspects

        The judge compares the AKR response against the reference answer to assess coverage completeness.
        """)

        st.markdown("""
        **Evaluation criteria:**
        """)
        st.markdown("""
        - Are all key points from the reference answer covered in the AKR response?
        - Is critical context included?
        - Are important caveats or considerations mentioned?
        - Does the AKR response address the full scope of the question?
        """)

        st.markdown("""
        ---
        **Scoring scale (0.0-1.0 continuous):**
        - **0.0-0.3:** Missing most key information
        - **0.4-0.6:** Partial coverage with gaps
        - **0.7-0.8:** Most aspects covered adequately
        - **0.9-1.0:** Comprehensive coverage of all aspects
        """)

    with eval_col3:
        st.subheader("3️⃣ Helpfulness Evaluator")
        st.markdown("""
        **Focus:** Actionable guidance and usefulness

        The judge evaluates whether the AKR response is as helpful and actionable as the reference answer.
        """)

        st.markdown("""
        **Evaluation criteria:**
        """)
        st.markdown("""
        - Does the AKR response provide actionable next steps?
        - Is the information presented in a useful way?
        - Would an engineer know what to do next?
        - Is the level of technical detail appropriate?
        """)

        st.markdown("""
        ---
        **Scoring scale (0.0-1.0 continuous):**
        - **0.0-0.3:** Vague or not actionable
        - **0.4-0.6:** Somewhat helpful but lacking clarity
        - **0.7-0.8:** Helpful with clear guidance
        - **0.9-1.0:** Exceptionally helpful and actionable
        """)

    st.markdown("---")

    st.warning("""
    📝 **Note on Evaluation Criteria:** The criteria questions above (e.g., "Is the information factually correct?",
    "Does it cover all key aspects?") are **explanatory guides** that describe what each dimension assesses.
    They are **not** the actual prompts sent to the LLM judge.

    Instead, the LLM receives:
    - **Scoring guidance** (what 1.0 vs 0.7 vs 0.3 means for each dimension)
    - **Both answers** (reference answer + AKR response)
    - **Question context** (category, difficulty, expected route)
    - **A simple request** to compare and score

    The judge applies its understanding based on this guidance rather than answering explicit checklist questions.
    See the expandable section below for the actual prompt structure.
    """)

    # Show actual prompt structure
    with st.expander("🔍 **See Actual LLM Prompt Structure**", expanded=False):
        st.markdown("""
        Here's what's **actually sent** to GPT-4o for evaluation:
        """)

        st.markdown("##### System Prompt (Scoring Guidance)")
        st.code("""
You are an expert evaluator for an AI assistant system called Agentic Knowledge Router (AKR).

Your task is to evaluate the quality of an AI-generated answer by comparing it to a reference answer.

You will score the response on three dimensions using a continuous scale from 0.0 to 1.0:

1. Accuracy (0.0-1.0):
   - 1.0: Factually correct, no errors, aligns perfectly with reference
   - 0.7-0.9: Mostly correct with minor inaccuracies
   - 0.4-0.6: Some correct information but notable errors
   - 0.0-0.3: Incorrect or misleading information

2. Completeness (0.0-1.0):
   - 1.0: Addresses all aspects of the question thoroughly
   - 0.7-0.9: Covers most key points with minor omissions
   - 0.4-0.6: Addresses some aspects but missing important details
   - 0.0-0.3: Incomplete or fails to answer the question

3. Helpfulness (0.0-1.0):
   - 1.0: Clear, actionable, well-structured, appropriate detail level
   - 0.7-0.9: Helpful with minor clarity or structure issues
   - 0.4-0.6: Somewhat helpful but could be clearer or better organized
   - 0.0-0.3: Confusing, unhelpful, or inappropriate for the context
        """, language="text")

        st.markdown("##### User Prompt (Data + Request)")
        st.code("""
Evaluate this AI assistant response:

**Original Question:**
"Service is throwing 'Connection pool exhausted' errors - how do I fix this?"

**Category:** Debugging
**Difficulty:** Easy

**Reference Answer (gold standard):**
"The 'Connection pool exhausted' error typically occurs when the number of database
connections exceeds the configured limit. To resolve this, you can increase the
connection pool size in your database configuration..."

**AI Response to Evaluate:**
"The error means your database has run out of available connections. Check your
connection pool settings and increase max_connections if needed..."

**Response Metadata:**
- Route taken: doc (expected: doc)
- Confidence: 0.95
- Sources: ["database-troubleshooting.md"]

Please provide:
1. Accuracy score (0.0-1.0) with specific reasoning
2. Completeness score (0.0-1.0) with specific reasoning
3. Helpfulness score (0.0-1.0) with specific reasoning
4. Factual errors (list any specific errors found, empty if none)
5. Missing aspects (list key information that should be included, empty if none)

Evaluate thoroughly and provide your structured response.
        """, language="text")

        st.info("""
        💡 **How prompts are sent:** Both the system prompt and user prompt shown above are sent together
        in a **single API call** to GPT-4o. They use different message roles (system role for guidelines,
        user role for the actual evaluation data) but are combined in one request for efficiency.
        """)

        st.markdown("""
        **What's NOT sent:**
        - ❌ Explicit criteria questions (e.g., "Is the information factually correct?")
        - ❌ Checklist prompts asking the judge to verify each aspect
        - ❌ Step-by-step instructions to check specific conditions

        **What IS sent:**
        - ✅ Scoring guidance (what different score ranges mean)
        - ✅ Both answers for comparison
        - ✅ Context about the question
        - ✅ Simple request for structured scores with reasoning

        The LLM applies its judgment based on the scoring guidance and comparison task.
        """)

    st.info("""
    **Why continuous 0.0-1.0 scale?** Continuous scoring is more reliable than discrete Likert scales
    (e.g., 1-5 or 1-10) because it captures nuanced quality differences and reduces anchoring bias.
    LLMs can provide more precise evaluations when not constrained to discrete buckets.
    """)

    st.info("""
    **Why three dimensions?** Separating accuracy, completeness, and helpfulness allows us to detect
    specific types of regressions. For example, a model downgrade might maintain accuracy but reduce
    helpfulness. A prompt change might improve completeness but introduce factual errors.
    """)

    st.success("""
    **Single Combined Evaluation:** All three dimensions are evaluated together in one LLM API call for
    efficiency and consistency. The judge receives the reference answer, the AKR response, and question
    context, then returns structured scores with detailed reasoning for each dimension. This comparison-based
    approach is more reliable than absolute scoring.
    """)

    st.markdown("---")

    # Concrete Example Walkthrough
    st.header("🔍 Concrete Example: End-to-End Evaluation")

    st.markdown("""
    Let's walk through a real test case from the debugging domain to see exactly how the evaluation
    pipeline works in practice.
    """)

    # Example test case
    st.subheader("Step 1: Test Case Input")

    st.markdown("""
    **Test ID:** `dbg_001`
    **Category:** Debugging
    **Difficulty:** Easy
    """)

    st.code("""
Question: "Service is throwing 'Connection pool exhausted' errors - how do I fix this?"

Expected Route: doc
Expected Entities: ["connection pool", "database connection"]

Reference Answer:
"The 'Connection pool exhausted' error typically occurs when the number of database
connections exceeds the configured limit. To resolve this, you can increase the
connection pool size in your database configuration. Additionally, ensure that
connections are properly closed after use to prevent leaks. Monitoring tools can
help identify long-running queries that may be holding connections open."
    """, language="text")

    # AKR Response
    st.subheader("Step 2: AKR System Response")

    st.markdown("""
    The test case is sent to the AKR system at `http://localhost:8000/query`. The system processes
    the query through its routing logic and returns:
    """)

    st.code("""
{
  "route_taken": "doc",
  "answer": "The 'Connection pool exhausted' error means your database has run out of
             available connections. This usually happens when the connection pool size
             is too small for your workload, or connections aren't being released properly.
             To fix this, increase the max_connections parameter in your database config,
             ensure your application closes connections after use, and use monitoring to
             identify connection leaks from long-running queries.",
  "sources": ["docs/database-troubleshooting.md", "docs/connection-pooling.md"],
  "latency_ms": 847,
  "confidence": 0.92
}
    """, language="json")

    # Evaluation Process
    st.subheader("Step 3: Three-Dimensional Evaluation")

    st.markdown("""
    Now the LLM-as-a-Judge (GPT-4o) evaluates the AKR response across three dimensions.

    **What the judge receives:**
    """)

    st.code("""
**Original Question:**
"Service is throwing 'Connection pool exhausted' errors - how do I fix this?"

**Category:** debugging | **Difficulty:** easy

**Reference Answer (gold standard):**
"The 'Connection pool exhausted' error typically occurs when the number of database
connections exceeds the configured limit. To resolve this, you can increase the
connection pool size in your database configuration. Additionally, ensure that
connections are properly closed after use to prevent leaks. Monitoring tools can
help identify long-running queries that may be holding connections open."

**AKR Response to Evaluate:**
"The 'Connection pool exhausted' error means your database has run out of
available connections. This usually happens when the connection pool size
is too small for your workload, or connections aren't being released properly.
To fix this, increase the max_connections parameter in your database config,
ensure your application closes connections after use, and use monitoring to
identify connection leaks from long-running queries."

**Response Metadata:**
- Route taken: doc (expected: doc)
- Confidence: 0.92
- Sources: docs/database-troubleshooting.md, docs/connection-pooling.md
    """, language="text")

    st.markdown("""
    The judge compares these two answers across three dimensions:
    """)

    # Accuracy evaluation
    with st.expander("🎯 Accuracy Evaluation", expanded=True):
        st.markdown("""
        **The judge compares the AKR response to the reference answer and evaluates:**

        **Judge reasoning:**
        - ✅ Correctly identifies the core issue (connection pool exhaustion)
        - ✅ Accurately describes the root causes (pool size, connection leaks)
        - ✅ Provides correct remediation steps (increase pool size, close connections, monitor)
        - ✅ Technical terminology is accurate

        **Score: 0.90**
        *Minor: Slightly less formal phrasing than reference, but all facts are correct*
        """)

    # Completeness evaluation
    with st.expander("📋 Completeness Evaluation", expanded=True):
        st.markdown("""
        **The judge checks if the AKR response covers all key aspects from the reference:**

        **Judge reasoning:**
        - ✅ Covers all 6 key aspects from reference answer
        - ✅ Includes both causes and all three solutions
        - ✅ Mentions monitoring for connection leaks
        - ✅ Provides context about typical scenarios

        **Score: 1.00**
        *All key information is present and well-covered*
        """)

    # Helpfulness evaluation
    with st.expander("💡 Helpfulness Evaluation", expanded=True):
        st.markdown("""
        **The judge evaluates whether the AKR response is as helpful and actionable as the reference:**

        **Judge reasoning:**
        - ✅ Provides clear, actionable steps (increase pool size, close connections, monitor)
        - ✅ Explains the "why" behind each recommendation
        - ✅ Appropriate technical level for debugging scenario
        - ⚠️ Could be more specific about where to find `max_connections` parameter

        **Score: 0.85**
        *Highly actionable but could include more specific configuration details*
        """)

    # Final Score
    st.subheader("Step 4: Overall Score and Decision")

    st.markdown("""
    **Score calculation:**
    ```
    Overall Score = (Accuracy + Completeness + Helpfulness) / 3
                 = (0.90 + 1.00 + 0.85) / 3
                 = 0.917
    ```

    **Pass threshold:** 0.70
    **Result:** ✅ **PASS** (0.917 ≥ 0.70)

    **Additional validation:**
    - ✅ Route matches expected: `doc` == `doc`
    - ✅ Response latency acceptable: 847ms < 5000ms
    - ✅ Confidence score high: 0.92 > 0.7
    """)

    st.success("""
    **Test case `dbg_001` passes all evaluation criteria.** The AKR system correctly routed the query,
    provided an accurate and complete response with actionable guidance, and met performance requirements.
    """)

    st.markdown("---")

    # Statistical Regression Detection
    st.header("Statistical Regression Detection")

    st.markdown("""
    AKR-Evals doesn't just evaluate individual test cases—it detects regressions by comparing
    evaluation runs statistically.
    """)

    st.subheader("Methodology: Two-Tier Statistical Testing")

    # Statistical tests
    stat_col1, stat_col2 = st.columns(2)

    with stat_col1:
        st.markdown("""
        **1. Pass Rate Analysis (Chi-Squared Test)**

        Compares the distribution of PASS/FAIL outcomes between two runs.

        **Null hypothesis:** Pass rates are equivalent between runs
        **Alternative hypothesis:** Pass rate has degraded significantly

        **Example:**
        ```
        Baseline:  142 PASS / 8 FAIL  (94.7% pass rate)
        Current:   128 PASS / 22 FAIL (85.3% pass rate)

        Chi-squared test: p-value = 0.003
        → Significant regression detected (p < 0.05)
        ```

        **Use case:** Detect when a change causes more test cases to fail
        """)

    with stat_col2:
        st.markdown("""
        **2. Quality Score Analysis (T-Test)**

        Compares the distribution of overall scores between two runs.

        **Null hypothesis:** Mean quality scores are equivalent
        **Alternative hypothesis:** Quality has degraded significantly

        **Example:**
        ```
        Baseline:  Mean score = 8.7, Std = 0.9
        Current:   Mean score = 7.8, Std = 1.2

        T-test: p-value = 0.002
        → Significant quality degradation (p < 0.05)
        ```

        **Use case:** Detect subtle quality degradation even when tests still pass
        """)

    st.info("""
    **Why both tests?** Pass rate analysis catches catastrophic failures. Quality score analysis
    catches subtle degradations. Together, they provide comprehensive regression detection.
    """)

    st.markdown("---")

    # Eval Coverage Design
    st.header("Eval Coverage Design Rationale")

    st.markdown("""
    The 150-test eval suite is carefully designed to balance comprehensive coverage with practical
    execution time and cost.
    """)

    st.subheader("Coverage Strategy: 5 Critical Domains")

    st.markdown("""
    Each domain represents a high-impact use case where AKR regression would have significant
    business consequences:

    | Domain | Tests | Why Critical |
    |--------|-------|--------------|
    | **Onboarding** | 30 | New hire productivity depends on accurate onboarding info |
    | **Policy** | 30 | Compliance risks if policy information is incorrect |
    | **Debugging** | 30 | Engineering velocity depends on accurate debugging guidance |
    | **Incidents** | 30 | Incident response time directly impacts system reliability |
    | **Architecture** | 30 | Architecture decisions have long-term technical debt implications |
    """)

    st.subheader("Test Case Difficulty Distribution")

    st.markdown("""
    Within each domain, test cases span three difficulty levels:

    - **Easy (40%):** Straightforward queries with clear answers
    - **Medium (40%):** Queries requiring context and nuanced understanding
    - **Hard (20%):** Complex queries requiring deep domain knowledge

    This distribution ensures evals catch both obvious failures and subtle quality degradations.
    """)

    st.markdown("---")

    # Developer Workflow
    st.header("Developer Workflow Integration")

    st.markdown("""
    Evals are integrated into the development lifecycle at multiple checkpoints:
    """)

    st.subheader("1. Local Development")

    st.code("""
# Engineer makes changes to AKR (prompt, model, routing logic)
$ git checkout -b feature/improve-routing

# Run evals locally before committing
$ akr-evals run v1 --akr-url http://localhost:8000

# Review results in dashboard
$ open http://localhost:8501

# Iterate until pass rate ≥ 95%
    """, language="bash")

    st.subheader("2. Continuous Integration")

    st.code("""
# .github/workflows/eval.yml
name: AKR Evals

on: pull_request

jobs:
  evaluate:
    runs-on: ubuntu-latest
    steps:
      - name: Run AKR Evals
        run: akr-evals run v1 --akr-url ${{ secrets.STAGING_AKR_URL }}

      - name: Check pass rate
        run: |
          PASS_RATE=$(akr-evals report --format json | jq '.pass_rate')
          if (( $(echo "$PASS_RATE < 0.95" | bc -l) )); then
            echo "Eval pass rate below 95%: $PASS_RATE"
            exit 1
          fi
    """, language="yaml")

    st.subheader("3. Pre-Deployment Gating")

    st.markdown("""
    ```
    PR created → CI runs evals → Pass rate < 95%? → Block merge
                                                   ↓
                               Pass rate ≥ 95%? → Allow merge → Deploy to staging
                                                                ↓
                                                    Run evals on staging → Pass? → Deploy to prod
    ```

    **Key principle:** Evals run *before* code reaches production, acting as an automated quality gate.
    """)

    st.markdown("---")

    # Scalable Architecture
    st.header("Scalable Evals Architecture")

    st.markdown("""
    The evaluation infrastructure is designed to scale efficiently as the test suite grows.
    """)

    st.subheader("Performance Characteristics")

    perf_col1, perf_col2, perf_col3, perf_col4 = st.columns(4)

    with perf_col1:
        st.metric("Test Suite Size", "150 cases", help="Current comprehensive coverage")

    with perf_col2:
        st.metric("Concurrency", "5x parallel", help="Concurrent test execution")

    with perf_col3:
        st.metric("Run Duration", "~6 min", help="Time to complete full eval suite")

    with perf_col4:
        st.metric("Judge Model", "GPT-4o", help="High-quality LLM-as-a-Judge")

    st.subheader("Architectural Principles")

    arch_col1, arch_col2 = st.columns(2)

    with arch_col1:
        st.markdown("""
        **Parallelization Strategy**

        - Test cases execute concurrently (5x parallelism)
        - Each test is independent (no shared state)
        - Rate limiting to respect API quotas
        - Graceful degradation on failures

        **Scaling path:** Increase concurrency as API limits allow
        """)

    with arch_col2:
        st.markdown("""
        **LLM-as-a-Judge Benefits**

        - No human annotation required (scales to 1000s of tests)
        - Consistent evaluation criteria (no inter-rater reliability issues)
        - Rapid iteration on rubrics and evaluation logic
        - Cost-efficient compared to human evaluation

        **Trade-off:** Judge model cost vs human annotation cost
        """)

    st.markdown("---")

    # Cost-Benefit Analysis
    st.header("Value Proposition")

    st.markdown("""
    Automated evals provide measurable ROI by catching regressions before production deployment.
    """)

    value_col1, value_col2 = st.columns(2)

    with value_col1:
        st.markdown("""
        **Cost of Production Regression**

        Based on real scenarios from the Introduction page:

        - **Scenario 1 (Architecture staleness)**
          80+ hours of engineering rework
          Delayed feature launch
          Rollback required

        - **Scenario 2 (Model downgrade)**
          40+ hours of lost productivity
          2x debugging time
          Model rollback

        **Average cost:** 40-80 engineering hours per incident
        """)

    with value_col2:
        st.markdown("""
        **Cost of Running Evals**

        - **Development time:** One-time setup cost
        - **Compute cost:** Negligible on existing infrastructure
        - **Judge LLM inference:** Primary ongoing cost
        - **Execution time:** ~6 minutes per run

        **Break-even:** Preventing 1 production regression
        **ROI:** Improves dramatically with expanded coverage
        """)

    st.success("""
    **Bottom line:** Automated evals catch issues before deployment, reducing incident response costs
    and maintaining system reliability. The investment in evaluation infrastructure pays for itself
    by preventing a single major production regression.
    """)

    st.markdown("---")

    # Back to Introduction
    st.info("""
    **Want a high-level overview?** Return to the **Introduction** page for strategic context,
    or explore **Results** to see actual evaluation data.
    """)
