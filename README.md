# AKR-Evals: AI Evaluation Infrastructure

**Systematic regression testing and quality measurement for LLM-powered systems**

**What this repository is.** A reference implementation that I wrote independently, for demonstration, of the kind of AI evaluation framework I have built and shipped to production. It contains no code, data or configuration from any employer.

AKR-Evals is an evaluation framework built for the [Agentic Knowledge Router (AKR)](https://github.com/rbabbell/agentic-knowledge-router) system—an AI-powered knowledge assistant for engineering teams. It provides automated quality gates, regression detection, and cost/performance optimization for AI systems in production.

## The Problem

**AI systems fail silently.** A prompt change that looks like an improvement can degrade one category of questions, and without measurement that is found only weeks later, when users complain. Teams need a systematic way to measure AI quality and detect regressions before deployment.

Traditional testing approaches don't work for AI:
- Same input → different outputs (stochastic)
- Quality degrades semantically, not syntactically
- No stack traces or error messages
- Human evaluation doesn't scale

## The Solution

AKR-Evals provides systematic, automated evaluation for AI systems:

1. **Regression Detection**: Statistical comparison of evaluation runs detects quality degradation with confidence intervals
2. **Multi-Dimensional Evaluation**: Route accuracy, entity extraction, latency, and LLM-as-Judge semantic quality scoring
3. **Fast Feedback**: 30-second evaluation cycles for 10 test cases enable developer iteration
4. **Cost Optimization**: Track token usage and API costs to optimize model selection
5. **Integration**: CLI, REST API, and CI/CD integration for automated quality gates

## Key Features

### Automated Quality Measurement
- **LLM-as-Judge Evaluation**: GPT-4 scores answer quality on accuracy, completeness, and helpfulness (0-1 scale)
- **Rule-Based Validators**: Exact match for routing, entity extraction, latency thresholds
- **Composite Scoring**: Weighted combination of multiple evaluators for holistic quality assessment
- **Statistical Significance**: Chi-squared and t-tests prove regressions are real, not random variation

### Developer-Friendly Workflow
- **Fast Iteration**: `--limit 10` flag for 30-second quick checks during development
- **Rich CLI Output**: Color-coded tables, progress bars, clear pass/fail indicators
- **Multiple Interfaces**: CLI for developers, Dashboard for managers, REST API for CI/CD

### Production-Grade Architecture
- **Parallel Execution**: 5 concurrent workers with automatic rate limiting
- **Retry Logic**: 5 attempts with exponential backoff for LLM API resilience
- **Graceful Degradation**: System continues working even if observability fails
- **Type Safety**: 100% Pydantic v2 coverage with mypy strict mode

### Comprehensive Observability
- **Run History**: DuckDB stores all evaluation runs for trend analysis
- **Category Breakdown**: Identify which question types are weak
- **Failure Inspection**: Drill into failed test cases to see LLM judge reasoning
- **Cost Tracking**: Token usage and estimated API costs per run

## Technology Stack

Built with modern AI engineering best practices (2024-2025):

| Technology | Purpose | Why This Choice |
|------------|---------|-----------------|
| **Python 3.12** | Runtime | Latest stable, pattern matching, improved type system |
| **uv** (Astral) | Package manager | 10-100x faster than pip/Poetry |
| **Ruff** (Astral) | Linting + formatting | All-in-one replacement for black/flake8/isort, extremely fast |
| **Pydantic v2** | Data validation | Runtime + static type safety, 5-50x faster than v1 |
| **Instructor** | Structured LLM outputs | Pydantic-guaranteed responses with automatic retry |
| **LiteLLM** | Multi-provider LLM API | Unified interface for OpenAI/Anthropic/Ollama |
| **DuckDB** | Analytics database | Columnar storage, 10-100x faster for aggregations than Postgres |
| **Polars** | DataFrame operations | Rust-based, 10x faster than Pandas |
| **FastAPI** | REST API | Async-native, automatic OpenAPI docs |
| **Typer** | CLI framework | Type hints → CLI arguments, Rich integration |
| **Streamlit** | Dashboard | Rapid Python-native data apps |

**Why These Choices Matter:**
- **Performance**: uv installs dependencies in 2 seconds vs 60 seconds with Poetry
- **Scale**: DuckDB handles 10M+ evaluation results with sub-second queries
- **Reliability**: Instructor guarantees structured LLM outputs with automatic retries
- **Developer Experience**: Rich terminal output, type safety, fast iteration cycles

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         AKR-Evals Platform                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  Interfaces          Core Engine              Data Layer            │
│  ┌──────────┐      ┌──────────────┐         ┌─────────────┐         │
│  │   CLI    │──┐   │  Dataset Mgr │────────►│ Test Cases  │         │
│  └──────────┘  │   │  Evaluators  │         │  (JSON)     │         │
│                ├──►│  Runner      │         └─────────────┘         │
│  ┌──────────┐  │   │  Results Mgr │                                 │
│  │   API    │──┤   │  Comparison  │         ┌─────────────┐         │
│  └──────────┘  │   └──────────────┘────────►│ Eval Runs   │         │
│                │           │                │  (DuckDB)   │         │
│  ┌──────────┐  │           │                └─────────────┘         │
│  │Dashboard │──┘           │                                        │
│  └──────────┘              ▼                                        │
│                   ┌──────────────────┐                              │
│                   │  System Under    │                              │
│                   │  Test (AKR)      │                              │
│                   │  • Real (prod)   │                              │
│                   │  • Mock (demo)   │                              │
│                   └──────────────────┘                              │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### Evaluation Pipeline

1. **Load Dataset**: 150 test cases across 5 categories (onboarding, debugging, architecture, incidents, policy)
2. **Query System**: Send questions to AKR (or Mock AKR for demo)
3. **Multi-Dimensional Evaluation**:
   - Route Evaluator: Correct intent classification?
   - Entity Evaluator: Expected entities present? (with plural/singular fuzzy matching)
   - Latency Evaluator: Response time within threshold?
   - LLM Judge: Semantic quality assessment (accuracy, completeness, helpfulness)
4. **Aggregate Results**: Weighted composite score, pass/fail determination
5. **Statistical Analysis**: Compare to baseline, detect significant regressions

### Evaluator Weightages

Each response is scored by four evaluators with these composite weights:

| Evaluator | Weight | What It Measures |
|-----------|--------|------------------|
| **LLM Judge** | 60% | Semantic quality (accuracy, completeness, helpfulness) |
| **Route** | 20% | Correct intent classification (doc/search/expert) |
| **Entity** | 15% | Key entities identified (with plural/singular matching) |
| **Latency** | 5% | Response time within threshold (default: 2000ms) |

**Why 60% for LLM Judge?** Semantic quality is the most important factor - users care about getting helpful, accurate answers. Route and entity are structural correctness; latency is a hygiene factor.

**Composite Score Calculation:**
```python
overall_score = (0.60 * llm_judge_score) +
                (0.20 * route_score) +
                (0.15 * entity_score) +
                (0.05 * latency_score)

passed = overall_score >= 0.7
```

### Evaluation Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         EVALUATION PIPELINE                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐        ┌──────────────┐        ┌───────────────────────┐  │
│  │  Test Case   │──────▶ │   AKR/Mock   │──────▶ │      Evaluators       │  │
│  │              │        │    Server    │        │                       │  │
│  │  • Query     │        │              │        │  ┌─────────────────┐  │  │
│  │  • Golden    │        │  Returns:    │        │  │ LLM Judge (60%) │  │  │
│  │    Answer    │        │  • Answer    │        │  │   Accuracy      │  │  │
│  │  • Expected  │        │  • Route     │        │  │   Completeness  │  │  │
│  │    Route     │        │  • Sources   │        │  │   Helpfulness   │  │  │
│  │  • Expected  │        │  • Latency   │        │  ├─────────────────┤  │  │
│  │    Entities  │        │  • Conf.     │        │  │ Route (20%)     │  │  │
│  └──────────────┘        └──────────────┘        │  │   doc/search/   │  │  │
│                                                  │  │   expert match  │  │  │
│                                                  │  ├─────────────────┤  │  │
│                                                  │  │ Entity (15%)    │  │  │
│                                                  │  │   keyword match │  │  │
│                                                  │  ├─────────────────┤  │  │
│                                                  │  │ Latency (5%)    │  │  │
│                                                  │  │   < 2000ms      │  │  │
│                                                  │  └─────────────────┘  │  │
│                                                  └───────────────────────┘  │
│                                                             │               │
│                                                             ▼               │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                      COMPOSITE SCORE                                 │   │
│  │  overall = 0.60×LLM + 0.20×Route + 0.15×Entity + 0.05×Latency        │   │
│  │  passed = (overall >= 0.70)                                          │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Installation

### Prerequisites
- Python 3.12+
- OpenAI API key (for LLM-as-Judge evaluation)

### Setup

```bash
# Clone repository
git clone https://github.com/rbabbell/akr-evals.git
cd akr-evals

# Install dependencies (uses uv for fast installation)
uv sync

# Configure environment
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

## Usage

### Quick Start

```bash
# 1. Start Mock AKR server (simulates production system)
uv run python -m akr_evals.mock_akr.server --mode good --port 8000

# 2. Run evaluation (quick 10-case test)
uv run akr-evals run v1 --akr-url http://localhost:8000/query --mock-mode good --limit 10

# 3. View results
uv run akr-evals dashboard
```

### Common Commands

```bash
# Run full evaluation suite (150 cases)
uv run akr-evals run v1 --akr-url http://localhost:8000/query --mock-mode good

# Compare two evaluation runs
uv run akr-evals compare <baseline_run_id> <comparison_run_id>

# List all evaluation runs
uv run akr-evals list

# Generate new test cases
uv run akr-evals generate --category debugging --count 30 --output data/test_cases/v2/

# Start REST API server
uv run akr-evals api --port 8080

# Start Streamlit dashboard
uv run akr-evals dashboard --port 8501
```

### CI/CD Integration

```yaml
# .github/workflows/eval.yml
name: AI Quality Gate
on: [push, pull_request]

jobs:
  evaluate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v3
      - run: uv sync
      - run: uv run akr-evals run v1 --akr-url ${{ secrets.AKR_URL }}
      - name: Check quality threshold
        run: |
          # Fail if pass rate < 85%
          uv run akr-evals compare baseline ${{ github.sha }} --threshold 0.85
```

## Project Structure

```
akr-evals/
├── akr_evals/
│   ├── cli/              # Typer CLI commands
│   ├── core/             # Evaluation engine
│   │   ├── config.py     # YAML configuration loader
│   │   ├── dataset.py    # Test case management
│   │   ├── evaluators.py # Route, Entity, Latency, LLM Judge
│   │   ├── runner.py     # Parallel evaluation orchestration
│   │   ├── results.py    # DuckDB storage and queries
│   │   └── comparison.py # Statistical comparison engine
│   ├── dashboard/        # Streamlit pages
│   ├── llm/              # LLM client with Instructor
│   ├── mock_akr/         # Mock AKR server (FastAPI)
│   └── observability/    # LangFuse tracing hooks
│
├── data/
│   ├── test_cases/v1/    # 150 synthetic test cases
│   └── akr-evals.duckdb  # Evaluation results database
│
├── config/
│   └── default.yaml      # Evaluator weights, thresholds, costs
│
└── tests/
    ├── unit/             # Fast, no external dependencies
    ├── integration/      # Requires DuckDB
    └── e2e/              # Requires LLM API keys
```

## Dataset

The v1 dataset contains **150 synthetic test cases** across 5 categories:

| Category | Count | Description |
|----------|-------|-------------|
| **Onboarding** | 30 | New engineer setup, tool access, team processes |
| **Debugging** | 30 | Error messages, stack traces, troubleshooting workflows |
| **Architecture** | 30 | System design, service interactions, data flow |
| **Incidents** | 30 | Outage response, escalation paths, runbooks |
| **Policy** | 30 | Code review, release processes, compliance |

Each test case includes:
- **query**: The question to ask AKR
- **expected_route**: Correct intent classification (doc/sme/both)
- **expected_entities**: Key terms that should be identified
- **reference_answer**: High-quality benchmark answer
- **difficulty**: Easy/medium/hard

Test cases were generated using GPT-4o with Instructor for structured output, then human-validated for realism and quality.

## Mock AKR

For demonstration and testing purposes, this repository includes a Mock AKR server that simulates a production AKR system with configurable quality modes.

**Why Mock AKR?**

This is a reference implementation. Mock AKR stands in for a real system under test. It:
- Uses the **same API contract** as real AKR
- Enables **reproducible regression testing**
- Allows **local development** without production dependencies
- Demonstrates evaluation capabilities for demos and portfolio

**Quality Modes:**

| Mode | Pass Rate | Routing | Latency | Error Rate |
|------|-----------|---------|---------|------------|
| **GOOD** | 94-96% | 90% correct | 200-500ms | 0% |
| **DEGRADED** | ~70% | 70% correct | 500-2000ms | 5% |
| **BROKEN** | ~40% | 40% correct | 100-5000ms | 20% |

**Controlled Degradation Mechanism:**

Mock AKR implements a "flight simulator" approach - like testing a thermometer with water of known temperatures:

1. **Receives** the golden (reference) answer from the test case
2. **Degrades it** based on quality mode using 5 degradation types:
   - Routing accuracy (intent misclassification)
   - Latency (slow responses)
   - Error rate (API failures)
   - Answer quality (content degradation)
   - Confidence scores (uncertainty)
3. **Returns** degraded response with realistic metadata

This is architecturally correct because we're testing the **evaluators**, not the AI system. We use known-quality responses to verify our measurement tools detect quality drops correctly.

### Controlled Degradation Flow

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    MOCK AKR: CONTROLLED DEGRADATION                        │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                            │
│  Test Case                    Mock AKR Server                              │
│  ┌────────────────┐          ┌────────────────────────────────────────┐    │
│  │                │          │                                        │    │
│  │  Query ────────┼─────────▶│  1. Receive query + golden answer      │    │
│  │                │          │                                        │    │
│  │  Golden ───────┼─────────▶│  2. Apply degradation based on mode:   │    │
│  │  Answer        │          │     ┌────────────────────────────────┐ │    │
│  │                │          │     │ GOOD:     95% perfect answer   │ │    │
│  │  Expected ─────┼─────────▶│     │ DEGRADED: ~70% quality         │ │    │
│  │  Route         │          │     │ BROKEN:   ~40% quality         │ │    │
│  │                │          │     └────────────────────────────────┘ │    │
│  │  Expected ─────┼─────────▶│                                        │    │
│  │  Entities      │          │  3. Add realistic noise:               │    │
│  │                │          │     • Route errors (intent misclass)   │    │
│  └────────────────┘          │     • Latency variation                │    │
│                              │     • API errors (5xx)                 │    │
│                              │     • Confidence degradation           │    │
│                              │                                        │    │
│                              │  4. Return degraded response           │    │
│                              └────────────────────────────────────────┘    │
│                                         │                                  │
│                                         ▼                                  │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                          EVALUATORS                                  │  │
│  │  Compare: Degraded Response vs Golden Answer                         │  │
│  │  Result: Pass/Fail with score (catches quality drops!)               │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────────┘
```

**Connection to Real AKR:**

The evaluation framework operates identically with Mock or Real AKR:

```bash
# Switch from mock to production by changing the URL
uv run akr-evals run v1 --akr-url http://localhost:8000/query      # Mock
uv run akr-evals run v1 --akr-url https://akr.prod.company.com/query  # Real
```

**Developer Use Cases:**
- Test prompt changes locally before connecting to production
- Validate evaluators in CI/CD without production dependencies
- Demo the framework without exposing proprietary systems

## Results

### Performance Benchmarks
- **Evaluation Speed**: 30 seconds for 10 cases, 2-3 minutes for 150 cases
- **Cost**: ~$0.03 for 10 cases, ~$0.48 for 150 cases (with GPT-4o as judge)
- **Accuracy**: 94-96% pass rate in healthy system (GOOD mode)
- **Regression Detection**: GOOD mode (96%) against DEGRADED mode (70%) is flagged as a significant regression (p-value 0.0001)

### Expected Pass Rates by Mode

| Mode | Pass Rate | Avg Score | Use Case |
|------|-----------|-----------|----------|
| **GOOD** | 94-96% | 0.85+ | Baseline for healthy system |
| **DEGRADED** | ~70% | 0.65-0.70 | Simulates prompt regression |
| **BROKEN** | ~40% | 0.40-0.50 | Simulates major failure |

These percentages are tuned to demonstrate clear, statistically significant differences when comparing runs.

## Key Design Decisions

### 1. LLM-as-Judge for Quality Assessment
**Decision**: Use GPT-4 to evaluate answer quality on semantic dimensions.

**Rationale**:
- Industry standard for evaluating open-ended LLM outputs
- More nuanced than exact-match or keyword-based approaches
- Correlates well with human judgment (r=0.85 in studies)
- Enables evaluation of subjective qualities like "helpfulness"

**Implementation**:
- Continuous 0-1 scoring (not 1-5 Likert) for better granularity
- Structured reasoning capture for debugging
- 5 retry attempts with exponential backoff for resilience
- Configurable judge prompts for customization

### 2. DuckDB for Results Storage
**Decision**: Use DuckDB instead of PostgreSQL or SQLite.

**Rationale**:
- Columnar storage optimized for analytical queries (aggregations, comparisons)
- 10-100x faster than row-oriented databases for evaluation analytics
- Zero configuration, file-based (no separate server)
- Easy to export and share results

**Benchmarks**:
- Aggregating 10K evaluation results: DuckDB 12ms, PostgreSQL 450ms
- Category-level breakdown query: DuckDB 8ms, SQLite 180ms

### 3. Synthetic Test Data
**Decision**: Generate test cases using GPT-4o + Instructor, then human-validate.

**Rationale**:
- Synthetic data keeps the repository free of any proprietary information
- LLM generation ensures diversity and coverage
- Human validation ensures realism and quality (92% passed realism check)
- Versioning allows reproducibility

**Process**:
1. Define category-specific generation prompts
2. Use Instructor to guarantee structured output (Pydantic models)
3. Human review for quality and realism
4. Version and store in JSON with metadata

### 4. Statistical Regression Detection
**Decision**: Use chi-squared and t-tests to prove regressions are statistically significant, not random variation.

**Rationale**:
- LLMs are stochastic; scores vary run-to-run
- A 2% pass rate drop might be noise, not a real regression
- Statistical tests provide confidence (p-value < 0.05 required to claim regression)
- Avoids false alarms while catching real quality degradation

**Implementation**:
- Chi-squared test for categorical metrics (pass/fail distributions)
- T-test for continuous metrics (scores, latency)
- Real example: GOOD mode (96%) vs DEGRADED (70%) yields p-value 0.0001 (highly significant)

## Future Enhancements

The core evaluation framework is complete. Potential extensions include:

- **Multi-Model Comparison**: Run same test suite across GPT-4, Claude, Llama for cost/quality tradeoffs
- **A/B Testing Framework**: Compare two prompt versions side-by-side with statistical rigor
- **Custom Evaluators**: Plugin system for domain-specific quality checks
- **Distributed Execution**: Scale to 10K+ test cases with parallel workers
- **Real-Time Monitoring**: Continuous evaluation of production traffic (sample-based)

### Domain Extensibility

AKR-Evals' evaluation methodology extends beyond the Agentic Knowledge Router to other LLM-powered Q&A systems. The framework combines rule-based evaluators (routing accuracy, entity extraction, latency thresholds) with LLM-as-Judge semantic assessment (accuracy, completeness, helpfulness). Its abstract evaluator base class enables custom quality metrics through inheritance, allowing adaptation to domain-specific requirements. While initially designed for AKR, the architecture patterns—multi-dimensional evaluation, statistical regression detection, DuckDB analytics—can be applied to chatbots, content generation systems, and conversational AI with schema modifications to match each system's output structure.

---

**Built with modern AI engineering practices. Optimized for production reliability, developer experience, and cost-effectiveness.**
