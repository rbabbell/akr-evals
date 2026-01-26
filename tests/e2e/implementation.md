# E2E Integration Tests - Implementation Guide

## Overview
This directory contains end-to-end (E2E) integration tests for AKR-Evals. These tests verify the complete system workflow from dataset loading through evaluation to results storage and visualization.

## Test Structure

### Fixtures (`conftest.py`)
Shared pytest fixtures provide test infrastructure:

- **`event_loop`**: Module-scoped async event loop for async fixtures
- **`mock_akr_server`**: Mock AKR FastAPI server (currently skipped due to async issues)
- **`temp_test_dataset`**: Creates minimal 10-case test dataset (2 per category)
- **`temp_db`**: Temporary DuckDB database with automatic cleanup
- **`e2e_config`**: Test configuration with temp resources
- **`results_manager`**: ResultsManager instance with temp database

### Test Files

#### `test_setup.py` - Fixture Smoke Tests
Verifies that all E2E fixtures work correctly:
- Dataset fixture creates valid test data
- Database fixture provides valid paths
- ResultsManager initializes correctly
- Mock server fixture (skipped - async issues)

#### `test_full_pipeline.py` - Full Pipeline Integration
Tests complete evaluation workflow:
- Dataset loading via DatasetManager
- AKR query execution (mocked HTTP)
- Evaluation with RouteEvaluator, EntityEvaluator, LatencyEvaluator
- Results storage in DuckDB
- Summary aggregation
- Pass rate verification (expects 100% for perfect mocks)

**Key Design**: Uses mocked HTTP responses instead of real server to avoid uvicorn/pytest async conflicts.

#### `test_regression.py` - Regression Detection
Tests quality degradation detection:
- Runs evaluation in GOOD mode (high-quality responses)
- Runs evaluation in DEGRADED mode (low-quality responses)
- Verifies GOOD mode has higher pass rate
- Verifies GOOD mode has higher average score
- Validates regression detection capability

**Key Insight**: Demonstrates how to detect quality regressions by comparing runs.

#### `test_cli.py` - CLI Workflow
Tests CLI commands via subprocess:
- `akr-evals dataset list` - Dataset listing
- `akr-evals dataset info` - Dataset details
- (Future) Full evaluation via CLI with server

**Key Pattern**: Uses subprocess to test actual CLI binary, not Python imports.

#### `test_dashboard.py` - Dashboard Data Integration
Tests dashboard data loading without UI:
- Database connection and query
- Run summary loading
- Detailed results loading
- Category aggregation
- Run comparison
- Cost analysis
- Empty database handling

**Key Approach**: Tests data integration layer only, not Streamlit UI rendering.

## Running Tests

### All E2E Tests
```bash
uv run pytest tests/e2e/ -v
```

### Specific Test File
```bash
uv run pytest tests/e2e/test_full_pipeline.py -v
```

### Specific Test Function
```bash
uv run pytest tests/e2e/test_full_pipeline.py::test_evaluation_pipeline_good_mode -v
```

### With Output
```bash
uv run pytest tests/e2e/test_full_pipeline.py -v -s
```

## Test Data

### Temp Dataset Structure
Each test gets an isolated temp dataset:
```
tmp_path/
└── test_cases/
    └── e2e_test/
        ├── metadata.json
        ├── onboarding.json (2 test cases)
        ├── debugging.json (2 test cases)
        ├── architecture.json (2 test cases)
        ├── incidents.json (2 test cases)
        └── policy.json (2 test cases)
```

### Temp Database
Each test gets an isolated DuckDB:
```
tmp_path/
└── e2e_test.duckdb
```

Auto-cleanup via pytest `tmp_path` fixture.

## Mocking Strategy

### HTTP Responses (Recommended)
```python
async def mock_akr_query(query: str):
    return AKRResponse(
        answer="Comprehensive answer with test and question keywords...",
        route="doc",
        confidence=0.9,
        sources=["internal_docs/test.md"],
        latency_ms=250,
    )

with patch.object(runner, '_query_akr', side_effect=mock_akr_query):
    summary = await runner.run(dataset_version, config_name, mock_mode)
```

**Why**: Avoids uvicorn/async issues, faster, more reliable.

### Server Fixture (Currently Skipped)
```python
@pytest.mark.skip(reason="Server fixture has async/uvicorn issues")
async def test_with_server(mock_akr_server: str):
    # Test that requires real HTTP server
    pass
```

**Why Skipped**: uvicorn Server in asyncio.create_task() has severe latency and event loop conflicts with pytest-asyncio.

**Future**: Will use subprocess-based server for real integration tests.

## Design Patterns

### 1. Isolated Temp Resources
Every test uses its own temp resources:
```python
def test_example(temp_test_dataset, temp_db):
    dataset_version, dataset_root = temp_test_dataset
    # Use isolated dataset and database
    # Automatic cleanup after test
```

### 2. Simplified Evaluators
E2E tests use basic evaluators without LLM judge:
```python
evaluators = [
    (RouteEvaluator(), 0.40),
    (EntityEvaluator(threshold=0.6), 0.35),
    (LatencyEvaluator(), 0.25),
]
evaluator = CompositeEvaluator(evaluators, pass_mode="all")
```

**Why**: Fast, deterministic, no API costs, no API key dependencies.

### 3. Data-Only Dashboard Tests
Dashboard tests verify data loading, not UI rendering:
```python
# Load data
runs = results_manager.list_runs()
results = results_manager.get_results(run_id)

# Verify data completeness
assert len(runs) == 2
assert all(r.run_id is not None for r in runs)

# Don't test Streamlit UI rendering
```

**Why**: UI rendering requires streamlit server, adds complexity. Data layer is what matters for integration.

## Troubleshooting

### Test Timeout
If tests hang, check for:
- Async/await issues in fixtures
- Server fixtures that don't cleanup
- Database locks

**Solution**: Use mocked HTTP instead of real server.

### Import Errors
```python
ModuleNotFoundError: No module named 'akr_evals'
```

**Solution**: Run via `uv run pytest` not `pytest` directly.

### Fixture Not Found
```python
fixture 'temp_test_dataset' not found
```

**Solution**: Check that `conftest.py` is in the same directory or parent directory.

### Database Locked
```
DatabaseError: database is locked
```

**Solution**: Ensure ResultsManager closes connections. Use temp_db fixture for isolation.

## Performance

Typical test execution times:
- `test_setup.py`: ~1.5s
- `test_full_pipeline.py`: ~5s (without LLM judge)
- `test_regression.py`: ~5s (two evaluations)
- `test_cli.py`: ~1.5s (subprocess overhead)
- `test_dashboard.py`: ~5s (two evaluations)

**Total**: ~15s for full E2E suite

With LLM judge (if enabled): ~60s+ per evaluation (depends on API latency and rate limits)

## Best Practices

### 1. Use Temp Resources
```python
# Good
def test_with_temp(temp_db: Path):
    manager = ResultsManager(db_path=temp_db)

# Bad - pollutes production database
def test_without_temp():
    manager = ResultsManager()  # Uses default path
```

### 2. Mock External Dependencies
```python
# Good - mocked HTTP
with patch.object(runner, '_query_akr', side_effect=mock_fn):
    result = await runner.run(...)

# Bad - real HTTP call to external service
result = await runner.run(...)  # May fail, slow, costs money
```

### 3. Verify Data Completeness
```python
# Good - check required fields
assert run.run_id is not None
assert run.total_count == 10
assert run.started_at is not None

# Bad - assume data is complete
print(run)  # May pass even if fields are None
```

### 4. Test Happy Path First
Start with basic success case, then add:
- Edge cases (empty dataset, etc.)
- Error cases (network failure, etc.)
- Performance cases (large dataset, etc.)

## Adding New E2E Tests

### Step 1: Identify Integration Scope
What components are you testing together?
- Dataset → Evaluation → Results?
- CLI → Database → Dashboard?
- Server → Evaluation → Storage?

### Step 2: Choose Fixtures
Use existing fixtures from `conftest.py`:
```python
@pytest.mark.asyncio
async def test_my_integration(
    temp_test_dataset: tuple[str, Path],
    temp_db: Path,
    e2e_config: Settings,
):
    dataset_version, dataset_root = temp_test_dataset
    # Your test here
```

### Step 3: Mock External Dependencies
Mock network calls, LLM APIs, etc.:
```python
async def mock_external_call(...):
    return MockResponse(...)

with patch.object(component, 'method', side_effect=mock_external_call):
    result = await component.run(...)
```

### Step 4: Verify Integration
Check that data flows correctly:
```python
# Run workflow
summary = await runner.run(...)

# Verify results stored
results = results_manager.get_results(summary.run_id)
assert len(results) == expected_count

# Verify data completeness
assert all(r.required_field is not None for r in results)
```

### Step 5: Cleanup
Fixtures handle cleanup automatically, but verify:
```python
# Temp resources auto-cleanup via pytest
# No manual cleanup needed if using fixtures
```

## Example: Adding Server E2E Test

When uvicorn/async issues are resolved:

```python
@pytest.mark.asyncio
async def test_evaluation_with_real_server(
    temp_test_dataset: tuple[str, Path],
    temp_db: Path,
    e2e_config: Settings,
    mock_akr_server: str,  # Server fixture (when fixed)
):
    """Test evaluation against real mock server."""
    dataset_version, dataset_root = temp_test_dataset

    # Components
    dataset_manager = DatasetManager(data_dir=dataset_root)
    results_manager = ResultsManager(db_path=temp_db)
    evaluator = build_default_evaluator()

    # Runner with real server URL
    runner = EvalRunner(
        akr_url=f"{mock_akr_server}/query",
        dataset_manager=dataset_manager,
        evaluator=evaluator,
        results_manager=results_manager,
        config=e2e_config,
    )

    # Run evaluation (real HTTP calls to server)
    summary = await runner.run(
        dataset_version=dataset_version,
        config_name="server_test",
        mock_mode="good",
    )

    # Verify
    assert summary.passed_count > 0
    assert summary.total_cost_usd >= 0.0
```

## References

- **pytest-asyncio**: https://pytest-asyncio.readthedocs.io/
- **pytest fixtures**: https://docs.pytest.org/en/stable/fixture.html
- **unittest.mock**: https://docs.python.org/3/library/unittest.mock.html
- **Pydantic**: https://docs.pydantic.dev/ (for data validation)

## Contact

For questions about E2E tests, see:
- `tests/e2e/conftest.py` - Fixture definitions and docstrings
- `tests/e2e/test_*.py` - Individual test files with detailed comments
- `/Users/ravi/claude/projects/akr-evals/local-utilities/documentation/ticket-22/CHANGES.md` - Implementation summary
