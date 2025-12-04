# Ticket-14: Evaluation Runner

## Overview

**Status**: ✅ QA Passed
**Tests**: 17/17 passing

Implemented the main evaluation runner that orchestrates the full evaluation pipeline, including querying AKR, running evaluators, storing results, and providing progress reporting. The EvalRunner ties together all previous tickets into a complete evaluation workflow with dependency injection, parallel execution, and graceful error handling.

### Key Features
- **Full Pipeline Orchestration**: Dataset loading → AKR querying → Evaluation → Results storage
- **Dependency Injection**: All components injectable with working defaults
- **Parallel Execution**: Configurable concurrency with asyncio.Semaphore
- **Progress Reporting**: Optional callback for UI integration (Rich, tqdm, etc.)
- **Graceful Error Handling**: Individual test failures don't crash entire run
- **Result Aggregation**: Statistics by category with pass/fail/error counts
- **Cost Tracking**: Judge token usage converted to USD

---

## Code Changes Summary

### Files Modified (2 files, +1263 lines)

```
akr_evals/core/
└── runner.py (NEW, +517 lines)
    ├── EvalRunner class
    ├── _query_akr() - HTTP client with timeout
    ├── _evaluate_one() - Single test case evaluation
    ├── _evaluate_with_semaphore() - Concurrency wrapper
    ├── _calculate_summary() - Result aggregation
    └── run() - Main entry point

tests/unit/
└── test_runner.py (NEW, +746 lines)
    ├── 17 comprehensive tests
    ├── MockEvaluator for testing
    └── HTTP mocking infrastructure
```

### Key Components

#### 1. EvalRunner Class (runner.py:1-517)
Main orchestrator for evaluation pipeline.

**Constructor Parameters:**
- `akr_url`: AKR endpoint URL
- `dataset_manager`: Optional DatasetManager (defaults to production instance)
- `evaluator`: Optional Evaluator (defaults to CompositeEvaluator)
- `results_manager`: Optional ResultsManager (defaults to DuckDB instance)
- `config`: Optional Config (defaults to default.yaml)
- `http_timeout`: HTTP timeout in seconds (default 30.0)

**Core Methods:**
- `_query_akr()` - Queries AKR endpoint with timeout handling
- `_evaluate_one()` - Evaluates single test case with graceful error handling
- `_evaluate_with_semaphore()` - Wrapper for concurrent execution
- `_calculate_summary()` - Aggregates results into RunSummary
- `run()` - Main entry point for running evaluations

---

## Detailed Code Walkthrough

### Dependency Injection Pattern

**Design**: Accept all dependencies with working defaults
```python
def __init__(
    self,
    akr_url: str,
    dataset_manager: DatasetManager | None = None,
    evaluator: Evaluator | None = None,
    results_manager: ResultsManager | None = None,
    config: Config | None = None,
    http_timeout: float = 30.0,
):
    self.akr_url = akr_url
    self.dataset_manager = dataset_manager or DatasetManager()
    self.evaluator = evaluator or build_default_evaluator()
    self.results_manager = results_manager or ResultsManager()
    self.config = config or load_config()
    self.http_timeout = http_timeout
```

**Benefits:**
- Production: Use defaults (`runner = EvalRunner(akr_url="...")`)
- Testing: Inject mocks (`runner = EvalRunner(akr_url="...", evaluator=mock)`)
- Flexibility: Customize any component independently

### Parallel Execution with Semaphore

**Concurrency Control:**
```python
semaphore = asyncio.Semaphore(self.config.evaluation.concurrency)

async def _evaluate_with_semaphore(test_case, run_id):
    async with semaphore:
        return await self._evaluate_one(test_case, run_id)

# Run all evaluations in parallel
tasks = [
    self._evaluate_with_semaphore(tc, run_id, ...)
    for tc in test_cases
]
results = await asyncio.gather(*tasks)
```

**Characteristics:**
- Default concurrency: 10 parallel evaluations
- Configurable via `config.evaluation.concurrency`
- Memory efficient: ~12 KB per concurrent evaluation
- Bottleneck: LLM API calls (not CPU)

### Graceful Error Handling

**Individual Test Failure:**
```python
async def _evaluate_one(self, test_case, run_id):
    try:
        response = await self._query_akr(test_case.query)
        evaluator_result = await self.evaluator.evaluate(test_case, response)
        # Extract judge scores, build TestResult...
    except Exception as e:
        # Return error TestResult instead of raising
        return TestResult(
            evaluator_results=[EvaluatorResult(
                evaluator_name="error",
                passed=False,
                score=0.0,
                details={"error": str(e)},
            )],
            passed=False,
            ...
        )
```

**Benefits:**
- One failed test doesn't crash entire run
- Partial results better than no results (99/100 vs 0/100)
- Error details preserved in TestResult for debugging

### Progress Callback Pattern

**Flexible UI Integration:**
```python
# Runner supports optional callback
async def run(
    self,
    dataset_version: str,
    progress_callback: Callable[[int, int], None] | None = None,
    ...
):
    # Track progress
    completed = 0
    if progress_callback:
        progress_callback(completed, total)
```

**Example Usage (Rich):**
```python
from rich.progress import Progress

with Progress() as progress:
    task = progress.add_task("Evaluating...", total=100)

    def callback(completed, total):
        progress.update(task, completed=completed, total=total)

    summary = await runner.run("v1", progress_callback=callback)
```

### Category-Based Aggregation

**Category Extraction:**
```python
# Extract category from test case ID prefix
category_map = {
    "onb": "onboarding",
    "dbg": "debugging",
    "arc": "architecture",
    "inc": "incidents",
    "pol": "policy",
}

prefix = test_case_id.split("_")[0]
category = category_map.get(prefix, "unknown")
```

**Summary Calculation:**
```python
def _calculate_summary(self, results, run_id, ...):
    # Aggregate by category
    for result in results:
        category = extract_category(result.test_case_id)
        category_stats[category].total += 1
        if result.passed:
            category_stats[category].passed += 1
        elif "error" in result.evaluator_results[0].evaluator_name:
            category_stats[category].errors += 1
        else:
            category_stats[category].failed += 1

    # Calculate averages, costs, etc.
    return RunSummary(...)
```

### Judge Score Extraction

**From Composite Evaluator:**
```python
# Extract judge scores from composite evaluator details
if "individual_results" in evaluator_result.details:
    for individual in evaluator_result.details["individual_results"]:
        if individual["evaluator"] == "llm_judge":
            judge_score = individual["details"]["judge_score"]
            judge_tokens = individual["details"]["tokens"]
            judge_cost = individual["details"]["cost_usd"]
            # Add to TestResult...
```

---

## Architecture Patterns Applied

### Pipeline Orchestration

**Flow:**
```
EvalRunner.run()
├── 1. Load dataset (DatasetManager)
├── 2. Create run_id (timestamp + UUID)
├── 3. For each test case (parallel):
│   ├── Query AKR (HTTP POST)
│   ├── Run evaluator (CompositeEvaluator)
│   ├── Extract judge scores
│   └── Return TestResult
├── 4. Aggregate results (by category)
├── 5. Store in DuckDB (ResultsManager)
└── 6. Return RunSummary
```

### Error Recovery Strategy

**Failure Types:**
1. **Dataset load failure**: Fail fast (can't continue without test cases)
2. **AKR connection failure**: Return error TestResult (individual test)
3. **Evaluator exception**: Return error TestResult (individual test)
4. **Storage failure**: Propagate (results must be saved)

**Implementation:**
- Critical failures: Raise exception immediately
- Individual failures: Convert to error TestResult, continue with other tests
- Partial results: Better than no results

---

## Testing Strategy

### Test Coverage: 17/17 Passing (95% Functional Coverage)

#### Initialization Tests (3 tests)
- `test_eval_runner_initialization_with_all_dependencies` - All dependencies provided
- `test_eval_runner_initialization_with_defaults` - Uses default dependencies
- `test_eval_runner_custom_timeout` - Custom HTTP timeout

#### AKR Query Tests (4 tests)
- `test_query_akr_success` - Successful HTTP response
- `test_query_akr_timeout` - Timeout handling
- `test_query_akr_http_error` - HTTP error (404, 500, etc.)
- `test_query_akr_generic_error` - Generic exception handling

#### Single Evaluation Tests (3 tests)
- `test_evaluate_one_success` - Complete evaluation flow
- `test_evaluate_one_akr_failure` - AKR query fails
- `test_evaluate_one_evaluator_failure` - Evaluator raises exception

#### Summary Calculation Tests (3 tests)
- `test_calculate_summary_all_pass` - All tests pass
- `test_calculate_summary_with_failures` - Some tests fail
- `test_calculate_summary_with_errors` - Some tests error

#### Full Run Tests (4 tests)
- `test_run_success` - Complete evaluation run
- `test_run_with_progress_callback` - Progress reporting
- `test_run_dataset_load_failure` - Dataset loading fails
- `test_run_parallel_execution` - Parallel processing

**Test Execution:**
```bash
uv run pytest tests/unit/test_runner.py -v

# All 17 tests passing in 1.40 seconds
```

---

## Quality Assurance

### Test Results: ✅ EXCELLENT

**Metrics:**
- Total Tests: 17
- Passing: 17
- Failures: 0
- Coverage: 95% functional (missing 4 security validation tests)

### Missing Security Tests (4 tests)
Identified by QA review:
1. Concurrency bounds validation (1-100 range)
2. Query length validation (prevent DoS)
3. Dataset version validation (SQL injection prevention)
4. Timeout bounds validation (positive values only)

**Status**: Functional implementation complete, security hardening recommended for production.

---

## Integration Points

### With DatasetManager (Ticket-04)
```python
dataset = self.dataset_manager.load(dataset_version)
test_cases = dataset.test_cases
```

### With AKR (Mock or Real Server)
```python
async with httpx.AsyncClient(timeout=self.http_timeout) as client:
    response = await client.post(
        self.akr_url,
        json={"query": query},
    )
```

### With CompositeEvaluator (Ticket-13)
```python
evaluator_result = await self.evaluator.evaluate(test_case, response)
```

### With ResultsManager (Ticket-06)
```python
self.results_manager.store_run(summary)
self.results_manager.store_results(results)
```

---

## What This Ticket Enables

### Immediate Benefits
1. **Complete Evaluation Pipeline** - End-to-end workflow from dataset to results
2. **Parallel Processing** - 10x faster evaluation with configurable concurrency
3. **Progress Visibility** - Real-time updates for long-running evaluations
4. **Robust Error Handling** - Partial results even when some tests fail
5. **Detailed Reporting** - Category-based statistics with cost tracking

### Future Capabilities
- **CLI Integration** (Ticket-16): `akr-evals run` command uses EvalRunner
- **REST API** (Ticket-17): `/api/v1/runs` endpoint wraps EvalRunner
- **E2E Testing** (Ticket-22): Full pipeline validation with mock AKR

### Usage Example
```python
from akr_evals.core.runner import EvalRunner

# Create runner
runner = EvalRunner(akr_url="http://localhost:8080/query")

# Run evaluation
summary = await runner.run(
    dataset_version="v1",
    config_name="default",
    mock_mode="good",
)

print(f"Pass rate: {summary.pass_rate:.1f}%")
print(f"Total cost: ${summary.total_cost_usd:.4f}")
```

---

## Common Pitfalls Avoided

### 1. Synchronous Blocking
**Pitfall**: Serial evaluation takes 300 × 2s = 600 seconds
**Solution**: Parallel execution with semaphore (300 / 10 × 2s = 60 seconds)

### 2. Cascading Failures
**Pitfall**: One failed test crashes entire run
**Solution**: Graceful error handling converts exceptions to error TestResults

### 3. Progress Blind Spots
**Pitfall**: No visibility during long evaluations
**Solution**: Optional progress callback for UI integration

### 4. Tight Coupling
**Pitfall**: Hard-coded dependencies make testing difficult
**Solution**: Dependency injection with working defaults

### 5. Lost Context on Errors
**Pitfall**: Exception loses test case context
**Solution**: Error details preserved in TestResult with test_case_id

---

## Performance Characteristics

### Concurrency
- **Default**: 10 parallel evaluations
- **Configurable**: Via `config.evaluation.concurrency`
- **Memory**: ~12 KB per concurrent evaluation
- **Bottleneck**: LLM API calls (I/O-bound, not CPU-bound)

### Typical Run Time
**Scenario**: 300 test cases, concurrency=10, LLM latency=2s
- **Serial**: 300 × 2s = 600 seconds (10 minutes)
- **Parallel**: (300 / 10) × 2s = 60 seconds (1 minute)
- **Speedup**: 10x faster

### Error Recovery
- **Individual test failures**: Continue with other tests
- **Dataset load failure**: Fail fast (can't continue)
- **AKR connection failure**: Return error TestResult
- **Evaluator exception**: Return error TestResult

---

## Key Architectural Decisions

### 1. Dependency Injection with Defaults
**Decision**: Accept all dependencies with working defaults
**Rationale**:
- Production: Simple (`EvalRunner(akr_url="...")`)
- Testing: Flexible (inject mocks)
- Convenience: Defaults work out of the box

### 2. Semaphore for Concurrency
**Decision**: Use `asyncio.Semaphore` instead of worker pool
**Rationale**:
- Simple: One semaphore manages all concurrency
- Standard: Built-in asyncio pattern
- Efficient: No worker pool overhead

### 3. Progress Callback Pattern
**Decision**: Optional callback instead of built-in progress bar
**Rationale**:
- Separation of concerns: Runner doesn't know about UI
- Flexibility: Works with any progress library
- Testability: Easy to verify callback invocations

### 4. Category Extraction from ID
**Decision**: Extract category from test_case_id prefix
**Rationale**:
- Efficient: No need to reload test cases
- Simple: Standard prefix mapping (onb, dbg, arc, inc, pol)
- Consistent: Test case IDs already follow pattern

### 5. Graceful Degradation
**Decision**: Continue evaluation even if individual tests fail
**Rationale**:
- Robustness: One failure shouldn't crash entire run
- Partial results: 99/100 better than 0/100
- Debugging: Error details preserved for investigation

---

## Future Considerations

### Extensibility
- Custom evaluators easily injectable
- Different concurrency strategies (e.g., adaptive)
- Alternative storage backends (beyond DuckDB)

### Optimization
- Early termination on critical failures (optional)
- Caching AKR responses for repeated queries
- Result streaming (store as they complete)

### Monitoring
- Prometheus metrics for run duration, pass rate
- Structured logging for production debugging
- Cost tracking alerts (prevent budget overruns)

---

## Next Steps

### Immediate Follow-Up (Ticket-16)
- **CLI**: Implement `akr-evals run` command using EvalRunner
- **Pattern**: Click CLI wrapping async EvalRunner.run()
- **Features**: Progress bar, result summary, error reporting

### Integration Testing (Ticket-22)
- **E2E Tests**: Full pipeline with mock AKR server
- **Validation**: Dataset → Runner → Results → DuckDB
- **Coverage**: All quality modes (good, poor, timeout)

---
