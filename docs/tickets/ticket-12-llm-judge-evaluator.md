# Ticket-12: LLM Judge Evaluator

## Overview

**Status**: ✅ QA Passed (Security Review Complete)
**Tests**: 19/19 passing (13 functional + 6 security)

Implemented `LLMJudgeEvaluator` for semantic quality assessment of AKR responses using an LLM as a judge. Evaluates responses on three dimensions (accuracy, completeness, helpfulness) with configurable thresholds. Security hardened with prompt length limits and defense-in-depth validation.

### Key Features
- **3-Dimension Scoring**: Accuracy, completeness, helpfulness (each 0.0-1.0)
- **Structured Outputs**: JudgeScore Pydantic model guarantees schema compliance
- **Configurable Thresholds**: Per-dimension pass/fail criteria from config
- **Cost Tracking**: Per-evaluation token and cost tracking
- **Security**: Prompt length limits (40K chars), defense-in-depth validation
- **Graceful Degradation**: Returns failed evaluation on errors (no crashes)

---

## Code Changes Summary

### Files Modified (3 files, +470 lines)

```
akr_evals/core/
└── evaluators.py (MODIFIED)
    └── +LLMJudgeEvaluator class (+140 lines)

akr_evals/llm/
└── judge.py (NEW - judge prompt building, 110 lines)

tests/unit/
└── test_evaluators.py (MODIFIED)
    └── +TestLLMJudgeEvaluator class (+220 lines, 19 tests)
    └── 13 functional tests + 6 security tests (added by QA)
```

### Key Components

#### 1. JudgeScore Schema (schemas.py:107-162)
Structured output model for LLM judge responses.

```python
class JudgeScore(BaseModel):
    """LLM judge evaluation scores."""

    accuracy: float = Field(..., ge=0.0, le=1.0,
                           description="Factual correctness (0.0-1.0)")
    completeness: float = Field(..., ge=0.0, le=1.0,
                                description="Coverage of all aspects (0.0-1.0)")
    helpfulness: float = Field(..., ge=0.0, le=1.0,
                               description="Clarity and actionability (0.0-1.0)")
    reasoning: str = Field(..., description="Explanation of scores")

    @property
    def average(self) -> float:
        """Average score across three dimensions."""
        return (self.accuracy + self.completeness + self.helpfulness) / 3
```

#### 2. LLMJudgeEvaluator Class (evaluators.py:370-530)
Evaluator that uses LLM for semantic quality assessment.

**Core Flow:**
1. Build judge prompt with length validation
2. Call LLM with structured output (JudgeScore)
3. Check each dimension against threshold
4. Return result with scores, reasoning, and cost

#### 3. Judge Prompt Builder (judge.py:45-82)
Constructs evaluation prompt with security validation.

**Validation:**
- Individual field length checks (query, reference_answer, response.answer)
- Total prompt length validation (≤40K chars default)
- Raises ValueError before LLM call (no cost if rejected)

---

## Detailed Code Walkthrough

### 3-Dimension Scoring System

**Evaluation Dimensions:**
1. **Accuracy (0.0-1.0)**: Factual correctness vs reference answer
   - 1.0: Perfectly accurate
   - 0.7-0.9: Mostly accurate with minor errors
   - 0.0-0.6: Significant factual errors

2. **Completeness (0.0-1.0)**: Coverage of all aspects
   - 1.0: Addresses all aspects comprehensively
   - 0.7-0.9: Covers most aspects, minor gaps
   - 0.0-0.6: Missing major aspects

3. **Helpfulness (0.0-1.0)**: Clarity and actionability
   - 1.0: Crystal clear, immediately actionable
   - 0.7-0.9: Clear but could be more actionable
   - 0.0-0.6: Confusing or not actionable

**Pass Criteria (ALL must pass):**
```python
passed = (
    accuracy >= min_accuracy AND
    completeness >= min_completeness AND
    helpfulness >= min_helpfulness
)
```

**Default Thresholds (from config):**
- min_accuracy: 0.7 (70%)
- min_completeness: 0.7 (70%)
- min_helpfulness: 0.7 (70%)

### Judge Prompt Construction

**Template:**
```python
def build_judge_prompt(test_case: TestCase, response: AKRResponse,
                       max_prompt_length: int = 40000) -> str:
    """Build judge prompt with security validation.

    Raises:
        ValueError: If any field or combined prompt exceeds max_prompt_length
    """
    # SECURITY: Pre-check individual field lengths
    if len(response.answer) > max_prompt_length:
        raise ValueError(f"Response answer length ({len(response.answer)}) exceeds maximum")

    prompt = f"""Evaluate this AI assistant response:

User Query: {test_case.query}

Reference Answer: {test_case.reference_answer}

Actual Response: {response.answer}

Score the response on three dimensions (0.0-1.0):
1. Accuracy: Factual correctness vs reference
2. Completeness: Coverage of all aspects
3. Helpfulness: Clarity and actionability

Provide reasoning for your scores."""

    # SECURITY: Validate total prompt length
    if len(prompt) > max_prompt_length:
        raise ValueError(f"Combined judge prompt length exceeds maximum")

    return prompt
```

### Security: Defense-in-Depth Validation

**Layer 1 - Pydantic Schema:**
- TestCase.query: max 500 chars
- TestCase.reference_answer: max 2000 chars
- Total TestCase fields: ~2500 chars max

**Layer 2 - build_judge_prompt:**
- AKRResponse.answer: max 40,000 chars (default)
- Total prompt: max 40,000 chars (default)
- Validates before LLM call (no cost if rejected)

**Layer 3 - LLMClient:**
- Final prompt: max 50,000 chars
- Catches any overflow from previous layers

**Cost Analysis:**
```
Max TestCase: 2500 chars
Max response.answer: 40000 chars
Template text: ~500 chars
Max total prompt: 43000 chars ≈ 10.75K tokens

Worst-case cost per evaluation:
gpt-4o: 10.75K × $0.0025 = $0.027 input + output ≈ $0.05 total
```

### Graceful Error Handling

**Prompt Validation Error:**
```python
try:
    prompt = build_judge_prompt(test_case, response)
except ValueError as e:
    # SECURITY: Reject before LLM call to avoid costs
    return EvaluatorResult(
        evaluator_name="llm_judge",
        passed=False,
        score=0.0,
        details={"error": "Judge prompt validation failed", "error_message": str(e)}
    )
```

**LLM Call Failure:**
```python
try:
    llm_response = await self.llm_client.complete(...)
except Exception as e:
    # Return failed evaluation, don't crash
    return EvaluatorResult(
        evaluator_name="llm_judge",
        passed=False,
        score=0.0,
        details={"error": "LLM judge call failed", "error_message": str(e)}
    )
```

---

## Architecture Patterns Applied

### LLM as Judge Pattern

**Why LLM Judge?**
- Semantic understanding beyond keyword matching
- Evaluates answer quality, not just correctness
- Can judge nuance (clarity, helpfulness, tone)
- Scales to diverse question types

**Trade-offs:**
- ✅ Semantic evaluation (vs rule-based)
- ✅ Flexible across question types
- ⚠️ Higher cost (~$0.05 per evaluation vs $0 for rules)
- ⚠️ LLM variance (temperature=0.0 for consistency)

### Structured Outputs via Instructor

**Benefit:** Guaranteed schema compliance
- Eliminates JSON parsing errors
- Automatic retries on validation failures
- Type-safe access to scores

---

## Testing Strategy

### Test Coverage: 19/19 Passing (100%)

#### Functional Tests (13 tests)
- Initialization (defaults, custom thresholds)
- Threshold validation (0.0-1.0 range)
- Successful evaluation (high scores → pass)
- Failed evaluation (low scores → fail)
- Partial pass (some dimensions fail)
- LLM failure handling (returns failed result)
- Cost tracking (tokens + cost)
- Boundary scores (0.0, 1.0, exactly at threshold)
- Prompt building (correct construction)

#### Security Tests (6 tests - Added by QA)
- `test_security_prompt_length_validation_response_answer` - 40K+ chars rejected
- `test_security_prompt_at_exact_limit` - Boundary accepted
- `test_security_custom_max_prompt_length` - Configurable limits
- `test_security_combined_prompt_length_validation` - Total prompt validated
- `test_security_llm_judge_handles_long_response_answer` - Graceful degradation
- `test_security_pydantic_already_protects_test_case_fields` - Defense-in-depth verified

**Test Execution:**
```bash
uv run pytest tests/unit/test_evaluators.py::TestLLMJudgeEvaluator -v

# All 19 tests passing in 1.05 seconds
```

---

## Quality Assurance

### Security Review: ✅ PASS (Critical Fixes Applied)

#### Security Issues Identified & Fixed

1. **Unbounded Judge Prompt Costs (MEDIUM)** - FIXED
   - **Issue**: No validation on response.answer length → unbounded LLM costs
   - **Fix**: 40K char limit in build_judge_prompt(), validated before LLM call
   - **Test**: 6 security tests verify validation

2. **Defense-in-Depth (LOW)** - VERIFIED SECURE
   - **Layer 1**: Pydantic validates TestCase fields
   - **Layer 2**: build_judge_prompt validates response.answer and total prompt
   - **Layer 3**: LLMClient validates final prompt
   - **Test**: `test_security_pydantic_already_protects_test_case_fields`

3. **Threshold Validation (LOW)** - VERIFIED SECURE
   - **Protection**: Constructor validates 0.0-1.0 range
   - **Test**: `test_llm_judge_evaluator_rejects_invalid_thresholds`

---

## Integration Points

### Current Dependencies
- `akr_evals.llm.client.LLMClient` - LLM calls with cost tracking
- `akr_evals.core.schemas.JudgeScore` - Structured output model
- `akr_evals.llm.judge` - Prompt building and system prompt

### Usage Example
```python
from akr_evals.core.evaluators import LLMJudgeEvaluator

# Initialize with defaults from config
evaluator = LLMJudgeEvaluator()

# Or customize thresholds
evaluator = LLMJudgeEvaluator(
    min_accuracy=0.8,        # Stricter (80%)
    min_completeness=0.7,    # Standard
    min_helpfulness=0.6      # More lenient
)

# Evaluate response
result = await evaluator.evaluate(test_case, response)

# Check results
if result.passed:
    print(f"✓ Quality acceptable (score: {result.score:.2f})")
    print(f"  Accuracy: {result.details['accuracy']}")
    print(f"  Completeness: {result.details['completeness']}")
    print(f"  Helpfulness: {result.details['helpfulness']}")
else:
    print(f"✗ Quality insufficient")
    print(f"  Reasoning: {result.details['reasoning']}")
```

---

## What This Ticket Enables

### Immediate Benefits
1. **Semantic Quality Assessment** - Beyond keyword matching
2. **3-Dimension Evaluation** - Accuracy, completeness, helpfulness
3. **Composite Evaluation Ready** - Combines with Route, Entity, Latency
4. **Cost Tracking** - Per-evaluation token and cost visibility

### Future Capabilities
- Composite evaluator with weighted scoring (Ticket-13)
- Regression detection via quality score trends
- Model comparison (GPT-4o vs Claude for judging)

---

## Common Pitfalls Avoided

### 1. Unbounded LLM Costs
**Pitfall**: No length limits → $100s per evaluation
**Solution**: 40K char limit, validated before LLM call

### 2. Binary Pass/Fail Only
**Pitfall**: No insight into *why* evaluation failed
**Solution**: 3-dimension scores + reasoning field

### 3. No Error Handling
**Pitfall**: LLM failure crashes entire evaluation run
**Solution**: Returns failed evaluation with error details

### 4. Threshold Inflexibility
**Pitfall**: Hard-coded thresholds don't fit all use cases
**Solution**: Configurable per-dimension thresholds

---

## Evaluation Considerations

### LLMJudgeEvaluator Characteristics

| Aspect | Value | Notes |
|--------|-------|-------|
| **Accuracy** | LLM-dependent | GPT-4o ~95% agreement with humans |
| **Cost** | ~$0.05 per evaluation | 10K input + 200 output tokens |
| **Latency** | 2-4 seconds | LLM API call time |
| **Reproducibility** | High (temp=0.0) | Same inputs → same outputs |

### Cost-Quality Trade-offs

| Model | Cost/Eval | Accuracy | Speed | Recommendation |
|-------|-----------|----------|-------|----------------|
| gpt-4o | $0.05 | Excellent | 2-3s | Default choice |
| gpt-4o-mini | $0.005 | Good | 1-2s | Cost-optimized |
| claude-3-5-sonnet | $0.06 | Excellent | 2-4s | Alternative |

---

## Performance Impact

### Latency
- **LLM call**: 2-4 seconds
- **With retry (1 failure)**: +1 second
- **Max (3 retries)**: +7 seconds total

### Cost per 1000 Evaluations
- gpt-4o: 1000 × $0.05 = $50
- gpt-4o-mini: 1000 × $0.005 = $5
- Compared to rule evaluators: $0 (no LLM calls)

---

## Key Architectural Decisions

### 1. 3-Dimension Scoring
**Rationale**: Provides granular feedback
- Single score too simplistic
- 3 dimensions balance detail vs complexity
- Each dimension has clear meaning

### 2. Continuous Scale (0.0-1.0)
**Rationale**: More nuanced than Likert 1-5
- Easier to aggregate with other evaluators
- Matches evaluator interface (0.0-1.0 scores)
- More flexible thresholds

### 3. All Dimensions Must Pass
**Rationale**: High bar for quality
- Prevents "averaging away" failures
- Response must be good on all dimensions
- Can adjust per-dimension thresholds if too strict

---

## Future Considerations

### Extensibility
- Add domain-specific dimensions (e.g., "politeness" for customer service)
- Support weighted dimension scoring
- Multi-model ensembles (GPT-4o + Claude consensus)

### Reliability
- Track inter-rater reliability (human vs LLM agreement)
- Identify systematic biases (length bias, politeness bias)
- A/B test different judge prompts

---

## Next Steps

### Immediate Follow-Up (Ticket-13)
- **CompositeEvaluator**: Combines Route, Entity, Latency, LLM Judge
- **Pattern**: Weighted aggregation of multiple evaluators

---

## Related Files

- **Implementation**: `akr_evals/core/evaluators.py:370-530`
- **Judge Prompts**: `akr_evals/llm/judge.py`
- **Schemas**: `akr_evals/core/schemas.py` (JudgeScore)
- **Tests**: `tests/unit/test_evaluators.py` (TestLLMJudgeEvaluator)

---
