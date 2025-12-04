# Ticket-10: Latency Evaluator

## Overview

**Status**: ✅ QA Passed (Security Review Complete)
**Tests**: 18/18 passing (37/37 total evaluator tests)

Implemented `LatencyEvaluator` to verify AKR response times meet performance requirements. Features linear scoring system (1.0 instant → 0.0 at threshold), config integration with override support, and comprehensive security protections including overflow handling.

### Key Features
- **Linear Scoring**: Graduated rewards for faster responses (not binary pass/fail)
- **Config Integration**: Default threshold from config (2000ms), overridable per use case
- **Security Hardened**: Overflow protection, input validation, defense-in-depth
- **Rich Metrics**: Latency_ms, max threshold, percentage used
- **Performance**: Nanosecond evaluation time, zero cost

---

## Code Changes Summary

### Files Modified (2 files, +355 lines)

```
akr_evals/core/
└── evaluators.py (MODIFIED)
    └── +LatencyEvaluator class (+87 lines)

tests/unit/
└── test_evaluators.py (MODIFIED)
    └── +TestLatencyEvaluator class (+268 lines, 18 tests)
    └── 14 functional tests + 4 security tests (added by QA)
```

### Key Components

#### LatencyEvaluator Implementation (evaluators.py:240-323)
Checks if response latency meets performance thresholds.

**Algorithm:**
1. Load threshold from config (default: 2000ms) or use constructor override
2. Check if latency_ms <= max_latency_ms
3. Calculate linear score: `1.0 - (latency / threshold)` (capped at 0.0)
4. Calculate percentage used for metrics

**Scoring Example (threshold=2000ms):**
- 0ms → score=1.0, passed=True (instant, 0% used)
- 1000ms → score=0.5, passed=True (50% used)
- 2000ms → score=0.0, passed=True (100% used, at boundary)
- 2500ms → score=0.0, passed=False (125% used, over threshold)

---

## Detailed Code Walkthrough

### Linear Scoring System

**Formula:**
```python
if latency_ms <= max_latency_ms:
    score = max(0.0, 1.0 - (latency_ms / max_latency_ms))
    passed = True
else:
    score = 0.0  # Capped at zero
    passed = False
```

**Scoring Table (2000ms threshold):**

| Latency | Calculation | Score | Pass | % Used |
|---------|-------------|-------|------|--------|
| 0ms     | 1.0 - 0/2000 | 1.0   | ✅   | 0%     |
| 500ms   | 1.0 - 500/2000 | 0.75  | ✅   | 25%    |
| 1000ms  | 1.0 - 1000/2000 | 0.5   | ✅   | 50%    |
| 2000ms  | 1.0 - 2000/2000 | 0.0   | ✅   | 100%   |
| 2500ms  | Capped | 0.0   | ❌   | 125%   |

**Why Linear?**
- Simple and predictable
- Fair proportional penalty
- Easy to interpret and explain
- Alternative (exponential) adds complexity without clear benefit

### Config Integration

**Default Loading:**
```python
def __init__(self, max_latency_ms: int | None = None):
    if max_latency_ms is None:
        config = load_config()  # Loads config/default.yaml
        max_latency_ms = config.thresholds.max_latency_ms  # 2000ms

    if max_latency_ms <= 0:
        raise ValueError(f"max_latency_ms must be positive, got {max_latency_ms}")

    self.max_latency_ms = max_latency_ms
```

**Config File (config/default.yaml):**
```yaml
thresholds:
  max_latency_ms: 2000  # Default: 2 seconds
```

**Usage:**
```python
# Use default from config
evaluator = LatencyEvaluator()  # max_latency_ms = 2000

# Override for specific use case
evaluator = LatencyEvaluator(max_latency_ms=1500)  # Stricter threshold
```

### Security Enhancements (Added by QA)

**Overflow Protection:**
```python
# Percentage calculation with overflow cap
percentage_used = min((latency_ms / self.max_latency_ms) * 100, 999999.9)
```

**Defense-in-Depth Validation:**
1. **Pydantic Schema**: `latency_ms >= 0` enforced at data model
2. **Constructor**: `max_latency_ms > 0` prevents division by zero
3. **Runtime**: Overflow cap prevents display issues with extreme values

---

## Architecture Patterns Applied

### Config-Driven Defaults

**Pattern**: Load defaults from centralized config, allow override at runtime

**Benefits:**
- Consistency across evaluators
- Easy global tuning via config file
- Flexibility for special cases via constructor override

**Implementation:**
```python
class LatencyEvaluator(Evaluator):
    def __init__(self, max_latency_ms: int | None = None):
        # Load from config if not specified
        if max_latency_ms is None:
            config = load_config()
            max_latency_ms = config.thresholds.max_latency_ms

        self.max_latency_ms = max_latency_ms
```

---

## Testing Strategy

### Test Coverage: 18/18 Passing (100%)

#### Functional Tests (14 tests)
- `test_latency_evaluator_has_name` - Verifies name = "latency"
- `test_latency_evaluator_custom_threshold` - Custom threshold works
- `test_latency_evaluator_default_from_config` - Config loading works
- `test_latency_evaluator_invalid_threshold_zero` - Rejects 0
- `test_latency_evaluator_invalid_threshold_negative` - Rejects negative
- `test_latency_evaluator_pass_fast_response` - 500ms passes
- `test_latency_evaluator_pass_at_threshold` - 2000ms passes (boundary)
- `test_latency_evaluator_fail_over_threshold` - 2500ms fails
- `test_latency_evaluator_instant_response` - 0ms perfect score
- `test_latency_evaluator_score_linear_scaling` - Verifies linear formula
- `test_latency_evaluator_different_thresholds` - Tests 1000ms/2000ms/3000ms
- `test_latency_evaluator_very_slow_response` - 10,000ms handled
- `test_latency_evaluator_edge_case_one_ms` - 1ms minimum threshold
- `test_latency_evaluator_details_structure` - Verifies output format

#### Security Tests (4 tests - Added by QA)
- `test_latency_evaluator_security_negative_latency_rejected_by_pydantic` - Schema validation
- `test_latency_evaluator_security_extremely_large_latency` - 1 hour (3,600,000ms)
- `test_latency_evaluator_security_max_int_latency` - sys.maxsize (no crash)
- `test_latency_evaluator_zero_latency` - 0ms edge case

**Test Execution:**
```bash
uv run pytest tests/unit/test_evaluators.py::TestLatencyEvaluator -v

# All 18 tests passing in <0.1s
```

---

## Quality Assurance

### Security Review: ✅ PASS (Vulnerabilities Fixed)

#### Security Issues Identified & Fixed
1. **Integer Overflow (MEDIUM)** - FIXED
   - **Issue**: Percentage calculation could overflow with extreme latency
   - **Fix**: Added cap `min(..., 999999.9)` to prevent overflow
   - **Test**: `test_latency_evaluator_security_max_int_latency`

2. **Input Validation (LOW)** - VERIFIED SECURE
   - **Issue**: Potential negative latency values
   - **Protection**: Pydantic `latency_ms >= 0` at schema level
   - **Test**: `test_latency_evaluator_security_negative_latency_rejected_by_pydantic`

3. **Division by Zero (LOW)** - VERIFIED SECURE
   - **Issue**: Zero threshold could crash
   - **Protection**: Constructor validates `max_latency_ms > 0`
   - **Test**: `test_latency_evaluator_invalid_threshold_zero`

#### Security Architecture
- **Defense-in-Depth**: 3 validation layers (Pydantic, constructor, runtime)
- **Overflow Protection**: Percentage capped at safe maximum
- **Safe Arithmetic**: Division always uses validated positive denominator
- **Config Security**: Uses `yaml.safe_load()`, API keys only from environment

---

## Integration Points

### Current Dependencies
- `akr_evals.core.schemas`: TestCase, AKRResponse, EvaluatorResult
- `akr_evals.core.evaluators`: Evaluator (base class)
- `akr_evals.core.config`: load_config, ThresholdsConfig

### Usage Example
```python
from akr_evals.core.evaluators import LatencyEvaluator

# Default threshold from config (2000ms)
evaluator = LatencyEvaluator()

# Evaluate response
result = await evaluator.evaluate(test_case, response)

# Check performance
if result.passed:
    print(f"✓ Response time: {result.details['latency_ms']}ms")
    print(f"  Score: {result.score:.2f}")
    print(f"  Used {result.details['percentage_used']}% of threshold")
else:
    print(f"✗ Too slow: {result.details['latency_ms']}ms")
    print(f"  Threshold: {result.details['max_latency_ms']}ms")
```

---

## What This Ticket Enables

### Immediate Benefits
1. **Performance Monitoring** - Track if responses meet latency SLAs
2. **Regression Detection** - Identify performance degradation over time
3. **Graduated Scoring** - Rewards faster responses (not just pass/fail)
4. **Flexible Thresholds** - Tune per environment (strict prod, lenient dev)

### Future Capabilities
- **Composite Evaluation** - Combine with Route + Entity + LLM Judge
- **Performance Analytics** - Analyze latency distribution across test cases
- **SLA Tracking** - Monitor p95/p99 latency metrics

---

## Common Pitfalls Avoided

### 1. Binary Pass/Fail Only
**Pitfall**: Treating 1ms and 1999ms the same (both pass)
**Solution**: Linear scoring rewards faster responses

### 2. Hard-Coded Thresholds
**Pitfall**: Threshold embedded in code, hard to tune
**Solution**: Config-driven with override support

### 3. Integer Overflow
**Pitfall**: Extreme latency values crash percentage calculation
**Solution**: Capped at 999,999.9% max

### 4. No Threshold Validation
**Pitfall**: Zero or negative threshold causes division errors
**Solution**: Constructor validates positive values

---

## Evaluation Considerations

### LatencyEvaluator Characteristics

| Aspect | Value | Notes |
|--------|-------|-------|
| **Accuracy** | Objective measurement | Depends on accurate timing |
| **Cost** | $0 | No API calls |
| **Latency** | Nanoseconds | Simple arithmetic |
| **Security** | Hardened | Overflow protection, validation |

### Default Threshold Analysis (2000ms)

**Why 2 seconds is reasonable:**
- LLM responses typically 500-3000ms
- User tolerance: ~2s before noticeable delay
- Industry standard: Many APIs target <2s p95
- Balanced: Not too strict, not too lenient

**Tuning Recommendations:**
- **Strict (1000ms)**: Cached or simple queries
- **Moderate (2000ms)**: Default for most use cases
- **Lenient (5000ms)**: Complex reasoning tasks

---

## Performance Impact

### Current Performance
- **Time Complexity**: O(1) constant time
- **Evaluation Time**: Nanoseconds (arithmetic only)
- **Memory**: O(1) - single result object

### Scalability
- Can evaluate millions of responses per second
- No I/O or external dependencies
- Suitable for real-time evaluation

---

## Key Architectural Decisions

### 1. Linear Scoring (vs Exponential)
**Rationale**: Simple, predictable, fair proportional penalty
- Easy to understand and debug
- No harsh penalties near threshold
- Alternative (exponential) adds complexity

### 2. Inclusive Threshold
**Decision**: `passed = latency_ms <= max_latency_ms`
**Rationale**: Lenient - responses at threshold still pass
- Matches user expectations ("max" means acceptable)
- Score is 0.0 at threshold (still passes but lowest)

### 3. Percentage Metric
**Rationale**: Shows proximity to threshold
- Works with any threshold value
- Actionable for identifying trends
- Example: 61.7% used = 1234ms / 2000ms

---

## Future Considerations

### Extensibility
- Could add non-linear scoring (exponential, step function)
- Could track percentile metrics (p50, p95, p99)
- Could support time-to-first-token measurement

---

## Next Steps

### Immediate Follow-Up (Ticket-11)
- **LLM Client**: Instructor + LiteLLM wrapper for structured outputs
- **Pattern**: Foundation for LLM Judge Evaluator

### Upcoming Tickets
- **Ticket-12**: LLMJudgeEvaluator (semantic quality scoring)
- **Ticket-13**: CompositeEvaluator (weighted aggregation)

---

## Related Files

- **Implementation**: `akr_evals/core/evaluators.py:240-323`
- **Tests**: `tests/unit/test_evaluators.py` (TestLatencyEvaluator class)
- **Config**: `config/default.yaml` (thresholds section)
- **Base Class**: `akr_evals/core/evaluators.py:1-57` (Evaluator)

---
