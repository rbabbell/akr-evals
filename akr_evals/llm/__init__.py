"""LLM integration for AKR-Evals."""

from akr_evals.llm.client import LLMClient, LLMResponse, get_instructor_client
from akr_evals.llm.judge import JUDGE_SYSTEM_PROMPT, build_judge_prompt
from akr_evals.llm.prompts import CATEGORY_PROMPTS, GENERATION_SYSTEM_PROMPT

__all__ = [
    "CATEGORY_PROMPTS",
    "GENERATION_SYSTEM_PROMPT",
    "JUDGE_SYSTEM_PROMPT",
    "LLMClient",
    "LLMResponse",
    "build_judge_prompt",
    "get_instructor_client",
]
