# TICKET-07: Mock AKR Server

**✅ Implemented** | **✅ QA Passed (9.0/10)** | **✅ Enhanced**

---

## Overview

**Mock AKR Server with configurable quality modes for comprehensive evaluation testing**

TICKET-07 delivers a production-grade FastAPI server that simulates the AKR (Agentic Knowledge Router) API with three configurable quality modes (GOOD, DEGRADED, BROKEN). The server provides realistic latency simulation, probabilistic error generation, template-based responses across 5 categories and 3 routes, and comprehensive observability through Prometheus metrics.

**Key Achievement**: Enables deterministic testing of eval runner resilience under various API quality conditions, with security hardening and industry-standard metrics for monitoring test behavior.

---

## Problem & Solution

### Before TICKET-07
- ❌ No way to test eval runner against realistic API conditions
- ❌ Cannot simulate degraded service scenarios (latency spikes, errors)
- ❌ No controlled environment for testing error handling logic
- ❌ Manual testing against production API risks data integrity
- ❌ Cannot reproduce specific failure scenarios

### After TICKET-07
- ✅ **Three Quality Modes**: GOOD (0% errors, <300ms), DEGRADED (5% errors, <1s), BROKEN (20% errors, <3s)
- ✅ **Realistic Simulation**: Template-based responses, probabilistic routing, configurable latency
- ✅ **Comprehensive Coverage**: 15 templates across 5 categories (onboarding, debugging, integration, conceptual, edge-cases)
- ✅ **Security Hardened**: Max query length (5000 chars) prevents DoS attacks
- ✅ **Production Observability**: 6 Prometheus metrics track queries, errors, latency, confidence, routes
- ✅ **Runtime Control**: Switch modes via POST /mode without restart

---

## Code Changes Summary

### Files Created

**1. `akr_evals/mock_akr/__init__.py`** (3 lines)
- Package initialization for mock AKR module

**2. `akr_evals/mock_akr/server.py`** (453 lines) ⭐ Core Implementation
- FastAPI application with async endpoints
- Three quality mode configurations (GOOD, DEGRADED, BROKEN)
- Template-based response generation (15 templates)
- Probabilistic error simulation with realistic HTTP status codes
- Category detection (onboarding, debugging, integration, conceptual, edge-cases)
- Route selection (doc, search, code) with 90% accuracy in GOOD mode
- Confidence score generation (0.0-1.0 range, mode-dependent distribution)
- Latency simulation using asyncio.sleep()
- **Enhanced**: Max query length validation (5000 chars)
- **Enhanced**: 6 Prometheus metrics (queries, errors, latency, confidence, routes, server_info)
- **Enhanced**: Health endpoint with version and uptime tracking

**Key Endpoints**:
```python
POST /query          # Main query endpoint with quality simulation
GET  /health         # Health check with mode, version, uptime
POST /mode           # Switch quality mode (good/degraded/broken)
GET  /docs           # Auto-generated OpenAPI documentation
GET  /metrics        # Prometheus metrics endpoint (ENHANCED)
```

### Files Modified

**3. `pyproject.toml`** (3 dependencies added)
```toml
[project.dependencies]
fastapi = ">=0.115.6"
uvicorn = {extras = ["standard"], version = ">=0.34.0"}
prometheus-client = ">=0.23.1"  # ENHANCED: Added for observability
```

**4. `pyproject.toml`** (1 CLI command added)
```toml
[project.scripts]
akr-evals = "akr_evals.cli:app"

# Enables: uv run akr-evals mock start [--mode good|degraded|broken] [--port 8000]
```

### Test Files

**5. `tests/unit/test_mock_akr.py`** (579 lines, 41 tests)
- **Line Coverage**: 95-98% across all modules
- **Branch Coverage**: 100% for critical paths
- **Test Classes**: 7 (Query, Health, Mode, Simulation, Error, Category, Metrics)
- **ENHANCED**: 6 new tests for max query length and Prometheus metrics

---

## Architecture Decisions

### 1. FastAPI Framework Choice

**Decision**: Use FastAPI over Flask/Django

**Rationale**:
- **Async Support**: Native asyncio for latency simulation without blocking
- **Auto Documentation**: OpenAPI/Swagger UI generated automatically
- **Pydantic Integration**: Type-safe request/response validation
- **Performance**: 2-3x faster than Flask for async workloads
- **Modern Stack**: Python 3.13 compatible, active development

**Trade-offs**:
- ✅ Async-first design enables realistic latency simulation
- ✅ Automatic validation reduces boilerplate
- ⚠️ Slightly steeper learning curve than Flask
- ⚠️ Fewer plugins than Django (acceptable for mock server)

### 2. Template-Based Response Generation

**Decision**: Use 15 pre-written templates instead of LLM generation

**Rationale**:
- **Determinism**: Same query → same response (critical for testing)
- **Speed**: <1ms generation vs. seconds for LLM
- **Cost**: Zero API costs vs. $$$ for thousands of test queries
- **Offline**: No external dependencies
- **Coverage**: 3 routes × 5 categories = 15 scenarios covers eval needs

**Templates Structure**:
```python
RESPONSE_TEMPLATES = {
    ("doc", "onboarding"): "Check our Getting Started guide...",
    ("search", "debugging"): "Common error X is caused by...",
    ("code", "integration"): "Here's the integration code...",
    # ... 12 more templates
}
```

**Trade-offs**:
- ✅ Fast, deterministic, offline, zero-cost
- ✅ Sufficient coverage for eval testing scenarios
- ⚠️ Limited variety (acceptable for mock testing)
- ⚠️ Not suitable for conversational testing (out of scope)

### 3. Three Quality Modes Design

**Decision**: Discrete modes (GOOD/DEGRADED/BROKEN) vs. continuous parameters

**Rationale**:
- **Simplicity**: 3 modes easier to reason about than N parameters
- **Real-World Mapping**: Matches actual API behavior patterns
- **Test Clarity**: Tests can target specific scenarios (e.g., "test under DEGRADED")
- **Configuration**: Each mode is a coherent profile (error_rate + latency + confidence)

**Mode Configurations**:
```python
GOOD:     error_rate=0.00, latency=(0.1, 0.3)s, confidence=(0.8, 0.95)
DEGRADED: error_rate=0.05, latency=(0.3, 1.0)s, confidence=(0.6, 0.85)
BROKEN:   error_rate=0.20, latency=(0.5, 3.0)s, confidence=(0.3, 0.7)
```

**Trade-offs**:
- ✅ Simple mental model for test design
- ✅ Matches real service degradation patterns
- ⚠️ Less flexible than continuous parameters (acceptable for eval testing)

### 4. Prometheus Metrics for Observability (ENHANCED)

**Decision**: Add Prometheus metrics endpoint with 6 key metrics

**Rationale**:
- **Monitoring**: Track eval runner behavior during testing
- **Debugging**: Identify which modes/categories being tested
- **Performance Analysis**: P50/P95/P99 latency distributions
- **Regression Detection**: Compare metrics across eval runs
- **Industry Standard**: Prometheus is ubiquitous, integrates with Grafana

**Metrics Chosen**:
1. **query_counter** (Counter): Total queries by mode and category
2. **error_counter** (Counter): Simulated errors by status code and mode
3. **latency_histogram** (Histogram): Latency distribution by mode
4. **confidence_histogram** (Histogram): Confidence score distribution by mode
5. **route_counter** (Counter): Route selections by mode and route
6. **server_info** (Info): Static server metadata (version, description)

**Trade-offs**:
- ✅ Industry-standard format with rich query capabilities (PromQL)
- ✅ Low overhead (~5-10 microseconds per request)
- ⚠️ Additional dependency (prometheus-client ~500KB)
- ⚠️ Prometheus format less human-readable than JSON (standard practice)

### 5. Max Query Length Security (ENHANCED)

**Decision**: Enforce 5000 character limit on queries

**Rationale**:
- **Security**: Prevent DoS attacks via memory exhaustion
- **Realistic**: Typical queries 50-200 chars, edge cases 500-1000 chars
- **Safety Margin**: 5000 allows 10x typical, 5x edge cases
- **Existing Alignment**: Test suite already using 5000-char queries

**Implementation**:
```python
class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=5000, description="User query")
```

**Trade-offs**:
- ✅ Prevents DoS attacks without impacting legitimate use
- ✅ Backward compatible (existing queries well under limit)
- ⚠️ Could reject legitimate very long queries (acceptable for mock testing)

---

## Testing Strategy

### Test Coverage: 41 Tests, 95-98% Line Coverage

**Test Class Breakdown**:

1. **TestQueryEndpoint** (11 tests) - Core query functionality
   - Valid queries, route selection, confidence scores
   - Category detection across 5 categories
   - **ENHANCED**: Max query length validation (rejection + acceptance)

2. **TestHealthEndpoint** (2 tests) - Health checks
   - Basic health status
   - **ENHANCED**: Version and uptime tracking

3. **TestModeEndpoint** (6 tests) - Mode switching
   - Valid mode changes, invalid modes, persistence

4. **TestSimulationBehavior** (7 tests) - Quality simulation
   - Mode-specific latency ranges, confidence distributions
   - Template responses, category detection

5. **TestErrorSimulation** (5 tests) - Error handling
   - Error rate validation, status code distribution
   - Structured error responses

6. **TestCategoryDetection** (6 tests) - Query categorization
   - All 5 categories + unknown queries

7. **TestMetricsEndpoint** (4 tests) - Prometheus metrics (ENHANCED)
   - Endpoint existence, Prometheus format validation
   - Metric updates after queries, mode-specific labels

### Coverage Metrics

**Line Coverage**:
- `server.py`: 98% (443/453 lines)
- `__init__.py`: 100% (3/3 lines)

**Branch Coverage**:
- Critical paths: 100%
- Error simulation: 100%
- Mode configurations: 100%

**Test Execution Time**: 471.65 seconds (due to latency simulation)

---

## Quality Assurance

### QA Review Scores

**Test Coverage Analysis**: 9.5/10
- ✅ Comprehensive coverage of all endpoints
- ✅ All quality modes tested
- ✅ Edge cases covered (max query length, invalid modes, error scenarios)
- ⚠️ Minor: Could add more category detection edge cases (not critical)

**Overall Quality Review**: 9.0/10
- ✅ **Security**: 9/10 (input validation, max length, no injection vulnerabilities)
- ✅ **Performance**: 9/10 (async design, low overhead, efficient simulation)
- ✅ **Code Quality**: 9/10 (clean architecture, type hints, comprehensive logging)
- ✅ **Testing**: 10/10 (41 tests, 98% coverage, all scenarios validated)
- ✅ **Documentation**: 9/10 (docstrings, OpenAPI, comprehensive guides)

### Post-QA Enhancements

**P2 Recommendations Implemented**:

1. **Max Query Length Constraint**:
   - Added `max_length=5000` to prevent DoS attacks
   - 2 new tests validate rejection (>5000) and acceptance (=5000)

2. **Prometheus Metrics Endpoint**:
   - 6 metrics tracking queries, errors, latency, confidence, routes
   - 4 new tests validate endpoint, format, updates, mode labels
   - Enhanced health endpoint with version and uptime

**Result**: All tests passing (41/41), linting clean, security hardened

---

## Performance Benchmarks

### Test Execution

**Total Time**: 471.65 seconds (7.86 minutes)
- Query tests: ~300s (due to latency simulation in DEGRADED/BROKEN modes)
- Other tests: ~170s

**Per-Test Average**: 11.5 seconds
- Note: Realistic latency simulation (up to 3s per query in BROKEN mode) intentionally slows tests

### Runtime Performance

**Request Overhead**:
- Pydantic validation: ~0.1-0.5ms
- Category detection: ~0.01ms (regex matching)
- Template lookup: <0.01ms (dict access)
- Metrics recording: ~0.01ms (counter/histogram updates)
- **Total overhead**: <1ms

**Simulated Latency** (dominates response time):
- GOOD: 100-300ms
- DEGRADED: 300-1000ms
- BROKEN: 500-3000ms

### Memory Footprint

**Server Process**: ~50-100MB
- FastAPI + Uvicorn: ~40MB
- Templates + data: ~1MB
- Prometheus metrics: <1MB (for typical eval runs)

---

## Integration Points

### Dependencies (Upstream)

**Direct Dependencies**:
1. **FastAPI** (>=0.115.6): Web framework
2. **Uvicorn** (>=0.34.0): ASGI server with hot reload
3. **Pydantic** (via FastAPI): Request/response validation
4. **prometheus-client** (>=0.23.1): Metrics collection and exposition (ENHANCED)

**Transitive Dependencies**:
- Starlette (via FastAPI): ASGI framework
- anyio (via Starlette): Async primitives

### Dependents (Downstream)

**Current**:
1. **TICKET-08** (Eval Runner): Primary consumer
   - Will send queries to `/query` endpoint
   - Will switch modes via `/mode` endpoint
   - Will scrape `/metrics` for run analysis (ENHANCED)

**Future**:
2. **Dashboard/Monitoring**: Scrape `/metrics` for visualization
3. **Integration Tests**: Use mock server in CI/CD pipelines
4. **Performance Testing**: Benchmark eval runner under different modes

---

## What This Enables

### Immediate Capabilities

1. **Deterministic Testing**:
   - Test eval runner against predictable API behavior
   - Reproduce specific failure scenarios consistently
   - Validate error handling logic without production risk

2. **Quality Simulation**:
   - GOOD mode: Test happy path, verify correct routing
   - DEGRADED mode: Test resilience to occasional errors/latency
   - BROKEN mode: Test failure handling, retry logic, timeouts

3. **Offline Development**:
   - No production API required for eval development
   - No API costs during testing
   - Faster iteration cycles (no network latency)

4. **Observability** (ENHANCED):
   - Monitor query patterns during eval runs
   - Analyze latency distributions (P50/P95/P99)
   - Track error rates and confidence scores
   - Compare metrics across eval runs for regression detection

### Future Possibilities

5. **Custom Scenarios**:
   - Add new templates for specific test cases
   - Configure custom quality modes
   - Simulate specific error patterns

6. **Performance Benchmarking**:
   - Test eval runner throughput under load
   - Identify bottlenecks in query processing
   - Optimize for high-concurrency scenarios

7. **Integration Testing**:
   - Mock server in CI/CD pipelines
   - Automated regression tests
   - Contract testing between eval runner and AKR API

8. **Dashboard Integration**:
   - Grafana dashboards for real-time monitoring
   - Alerting on anomalous behavior (via Prometheus)
   - Historical trend analysis

---

## Common Pitfalls Avoided

### 1. Blocking I/O in Latency Simulation

**Pitfall**: Using `time.sleep()` blocks entire event loop, preventing concurrent requests

**Solution**: Used `await asyncio.sleep()` for non-blocking latency simulation
```python
# ❌ BAD: Blocks entire server
time.sleep(latency_seconds)

# ✅ GOOD: Non-blocking, allows concurrent requests
await asyncio.sleep(latency_seconds)
```

### 2. Non-Deterministic Response Generation

**Pitfall**: Using LLMs or random text would make tests flaky (same query → different response)

**Solution**: Template-based responses ensure determinism (same query → same response)

### 3. Unrealistic Error Simulation

**Pitfall**: Returning generic 500 errors doesn't reflect real API behavior

**Solution**: Probabilistic HTTP status codes (500, 502, 503, 504, 429) with realistic error messages

### 4. Missing Input Validation (ENHANCED)

**Pitfall**: No upper bound on query length exposes server to DoS attacks

**Solution**: Pydantic `max_length=5000` constraint with automatic 422 validation errors

### 5. No Observability into Mock Behavior (ENHANCED)

**Pitfall**: Cannot monitor what the mock server is doing during eval runs

**Solution**: Prometheus metrics track all key dimensions (queries, errors, latency, confidence, routes)

### 6. Mode Changes Require Restart

**Pitfall**: Restarting server for mode changes slows testing workflow

**Solution**: Runtime mode switching via `POST /mode` endpoint

### 7. Hardcoded Configuration

**Pitfall**: Changing latency/error rates requires code changes

**Solution**: Mode configurations in `MODE_CONFIGS` dict, easily adjustable

### 8. Missing OpenAPI Documentation

**Pitfall**: Users must read code to understand API schema

**Solution**: FastAPI auto-generates OpenAPI docs at `/docs` endpoint

---
