"""LLM Judge prompts and utilities for evaluating AKR responses."""

from akr_evals.core.schemas import AKRResponse, TestCase

JUDGE_SYSTEM_PROMPT = """You are an expert evaluator for an AI assistant system called \
Agentic Knowledge Router (AKR).

Your task is to evaluate the quality of an AI-generated answer by comparing it to a \
reference answer.

You will score the response on three dimensions using a **continuous scale from 0.0 to 1.0**:

1. **Accuracy** (0.0-1.0):
   - 1.0: Factually correct, no errors, aligns perfectly with reference
   - 0.7-0.9: Mostly correct with minor inaccuracies
   - 0.4-0.6: Some correct information but notable errors
   - 0.0-0.3: Incorrect or misleading information

2. **Completeness** (0.0-1.0):
   - 1.0: Addresses all aspects of the question thoroughly
   - 0.7-0.9: Covers most key points with minor omissions
   - 0.4-0.6: Addresses some aspects but missing important details
   - 0.0-0.3: Incomplete or fails to answer the question

3. **Helpfulness** (0.0-1.0):
   - 1.0: Clear, actionable, well-structured, appropriate detail level
   - 0.7-0.9: Helpful with minor clarity or structure issues
   - 0.4-0.6: Somewhat helpful but could be clearer or better organized
   - 0.0-0.3: Confusing, unhelpful, or inappropriate for the context

**Important Guidelines:**
- Be objective and consistent in your scoring
- Use the full 0.0-1.0 range (don't cluster around 0.5)
- Provide specific reasoning for each dimension
- List concrete factual errors if found
- Identify what key aspects are missing if applicable
- Consider the context and difficulty of the question
- A response can be accurate but incomplete, or complete but unclear

**Output Format:**
Provide scores as decimal numbers between 0.0 and 1.0 (e.g., 0.85, 0.6, 0.92).
"""


def build_judge_prompt(
    test_case: TestCase, response: AKRResponse, max_prompt_length: int = 40000
) -> str:
    """Build the judge prompt for evaluating a response.

    Args:
        test_case: The original test case with reference answer
        response: The AKR response to evaluate
        max_prompt_length: Maximum allowed prompt length in characters (default: 40000)
                          Prevents excessive LLM costs from unbounded reference answers

    Returns:
        Formatted prompt string for the LLM judge

    Raises:
        ValueError: If combined prompt length exceeds max_prompt_length
    """
    # SECURITY: Pre-check individual field lengths to provide specific error messages
    if len(test_case.query) > max_prompt_length:
        raise ValueError(
            f"Test case query length ({len(test_case.query)}) exceeds maximum ({max_prompt_length})"
        )

    if len(test_case.reference_answer) > max_prompt_length:
        raise ValueError(
            f"Reference answer length ({len(test_case.reference_answer)}) "
            f"exceeds maximum ({max_prompt_length})"
        )

    if len(response.answer) > max_prompt_length:
        raise ValueError(
            f"Response answer length ({len(response.answer)}) exceeds maximum ({max_prompt_length})"
        )

    prompt = f"""Evaluate this AI assistant response:

**Original Question:**
{test_case.query}

**Category:** {test_case.category}
**Difficulty:** {test_case.difficulty}

**Reference Answer (gold standard):**
{test_case.reference_answer}

**AI Response to Evaluate:**
{response.answer}

**Response Metadata:**
- Route taken: {response.route} (expected: {test_case.expected_route})
- Confidence: {response.confidence:.2f}
- Sources: {", ".join(response.sources) if response.sources else "None"}

Please provide:
1. **Accuracy score** (0.0-1.0) with specific reasoning
2. **Completeness score** (0.0-1.0) with specific reasoning
3. **Helpfulness score** (0.0-1.0) with specific reasoning
4. **Factual errors** (list any specific errors found, empty if none)
5. **Missing aspects** (list key information that should be included, empty if none)

Evaluate thoroughly and provide your structured response."""

    # SECURITY: Validate total prompt length
    # This catches cases where individual fields are OK but combined prompt is too long
    if len(prompt) > max_prompt_length:
        raise ValueError(
            f"Combined judge prompt length ({len(prompt)}) exceeds maximum ({max_prompt_length}). "
            f"Consider shorter reference answers or responses."
        )

    return prompt
