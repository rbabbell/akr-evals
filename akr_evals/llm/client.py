"""LLM client wrapper using LiteLLM and Instructor for structured outputs."""

import asyncio
import os
import re
from functools import lru_cache
from typing import Any, TypeVar

import instructor
from litellm import acompletion
from pydantic import BaseModel

from akr_evals.core.config import load_config
from akr_evals.observability.langfuse import observe

T = TypeVar("T", bound=BaseModel)


class LLMResponse(BaseModel):
    """Response from LLM with cost tracking.

    Attributes:
        content: The structured response (Pydantic model instance)
        input_tokens: Number of tokens in the prompt
        output_tokens: Number of tokens in the response
        cost_usd: Estimated cost in USD for this call
        model: Model used for generation
    """

    content: Any
    input_tokens: int
    output_tokens: int
    cost_usd: float
    model: str


@lru_cache(maxsize=1)
def get_instructor_client() -> instructor.Instructor:
    """Get cached Instructor client for structured outputs.

    Returns:
        Instructor client wrapping LiteLLM's acompletion function

    Note:
        This function is cached to avoid recreating the client on every call.
        Uses JSON mode instead of function calling for better compatibility
        with complex nested structures and long prompts.
    """
    return instructor.from_litellm(acompletion, mode=instructor.Mode.JSON)


class LLMClient:
    """LLM client for structured outputs with cost tracking and retries.

    This client provides a unified interface for calling LLMs from multiple providers
    (OpenAI, Anthropic, Ollama) with structured Pydantic outputs via Instructor.

    Features:
    - Structured outputs using Instructor + Pydantic
    - Cost tracking per call
    - Automatic retries with exponential backoff
    - Multi-provider support via LiteLLM
    - API key sanitization in error messages

    Example:
        client = LLMClient(model="gpt-4o", temperature=0.0)
        response = await client.complete(
            prompt="Explain Python typing",
            response_model=MyPydanticModel
        )
        print(f"Cost: ${response.cost_usd:.4f}")
        print(f"Content: {response.content}")
    """

    def __init__(
        self,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        max_retries: int = 5,
        max_prompt_length: int = 50000,
    ) -> None:
        """Initialize LLM client.

        Args:
            model: Model identifier (e.g., "gpt-4o", "claude-3-sonnet-20240229")
                   If None, loads from config
            temperature: Sampling temperature (0.0-2.0). If None, loads from config
            max_tokens: Maximum tokens to generate. If None, uses model default
            max_retries: Maximum number of retry attempts on failure (default: 5)
            max_prompt_length: Maximum allowed prompt length in characters (default: 50000)
                              Prevents excessive API costs from unbounded prompts

        Raises:
            ValueError: If max_retries is negative or max_prompt_length is not positive
        """
        config = load_config()

        self.model = model or config.evaluation.judge_model
        self.temperature = temperature if temperature is not None else config.evaluation.temperature
        self.max_tokens = max_tokens

        # SECURITY: Validate retry count
        if max_retries < 0:
            raise ValueError(f"max_retries must be non-negative, got {max_retries}")
        self.max_retries = max_retries

        # SECURITY: Validate max prompt length
        if max_prompt_length <= 0:
            raise ValueError(f"max_prompt_length must be positive, got {max_prompt_length}")
        self.max_prompt_length = max_prompt_length

        # Model pricing (USD per 1K tokens)
        # SECURITY NOTE: Pricing accurate as of January 2025
        # Update regularly to prevent cost underestimation
        # Source: OpenAI/Anthropic pricing pages
        self.pricing = {
            "gpt-4o": {"input": 0.0025, "output": 0.01},
            "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
            "gpt-4-turbo": {"input": 0.01, "output": 0.03},
            "gpt-3.5-turbo": {"input": 0.0005, "output": 0.0015},
            "claude-3-opus-20240229": {"input": 0.015, "output": 0.075},
            "claude-3-sonnet-20240229": {"input": 0.003, "output": 0.015},
            "claude-3-haiku-20240307": {"input": 0.00025, "output": 0.00125},
            "claude-3-5-sonnet-20241022": {"input": 0.003, "output": 0.015},
        }

    @observe(name="llm_complete")
    async def complete(
        self,
        prompt: str,
        response_model: type[T],
        system_prompt: str | None = None,
    ) -> LLMResponse:
        """Call LLM with structured output using Instructor.

        Args:
            prompt: User prompt/query
            response_model: Pydantic model class for structured output
            system_prompt: Optional system prompt for model instructions

        Returns:
            LLMResponse with structured content and cost tracking

        Raises:
            ValueError: If prompt or system_prompt exceeds max_prompt_length
            RuntimeError: If all retries fail (with sanitized error message)
        """
        # SECURITY: Validate prompt length to prevent excessive costs
        if len(prompt) > self.max_prompt_length:
            raise ValueError(
                f"Prompt length ({len(prompt)}) exceeds maximum ({self.max_prompt_length})"
            )

        if system_prompt and len(system_prompt) > self.max_prompt_length:
            raise ValueError(
                f"System prompt length ({len(system_prompt)}) "
                f"exceeds maximum ({self.max_prompt_length})"
            )

        client = get_instructor_client()

        # Build messages
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        # Retry loop with exponential backoff
        last_exception = None
        for attempt in range(self.max_retries):
            try:
                # Call LLM with Instructor for structured output
                response = await client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    response_model=response_model,
                )

                # Extract usage info from the raw completion
                # Instructor attaches the raw response to the structured output
                usage = getattr(response, "_raw_response", None)
                if usage and hasattr(usage, "usage"):
                    input_tokens = usage.usage.prompt_tokens
                    output_tokens = usage.usage.completion_tokens
                else:
                    # Fallback: estimate tokens if not available
                    input_tokens = len(prompt.split()) * 1.3  # Rough estimate
                    output_tokens = 100  # Conservative estimate

                # Calculate cost
                cost_usd = self._calculate_cost(int(input_tokens), int(output_tokens))

                return LLMResponse(
                    content=response,
                    input_tokens=int(input_tokens),
                    output_tokens=int(output_tokens),
                    cost_usd=cost_usd,
                    model=self.model,
                )

            except Exception as e:
                last_exception = e
                if attempt < self.max_retries - 1:
                    # Exponential backoff with longer delays: 2s, 4s, 8s, 16s, 32s
                    # This gives more time for transient API issues to resolve
                    wait_time = 2 ** (attempt + 1)
                    await asyncio.sleep(wait_time)
                    continue
                # Final retry failed - sanitize error before raising
                safe_message = self._sanitize_error(str(e))
                raise RuntimeError(
                    f"LLM call failed after {self.max_retries} retries: {safe_message}"
                ) from last_exception

        # Should not reach here, but for type safety
        raise RuntimeError(f"LLM call failed: {last_exception}") from last_exception

    def _calculate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """Calculate cost in USD for token usage.

        Args:
            input_tokens: Number of input tokens
            output_tokens: Number of output tokens

        Returns:
            Estimated cost in USD
        """
        # Get pricing for model (default to gpt-4o if unknown)
        pricing = self.pricing.get(self.model, self.pricing["gpt-4o"])

        input_cost = (input_tokens / 1000) * pricing["input"]
        output_cost = (output_tokens / 1000) * pricing["output"]

        return input_cost + output_cost

    def check_api_key(self) -> bool:
        """Check if required API key is available.

        Returns:
            True if API key is configured, False otherwise
        """
        # For OpenAI models
        if self.model.startswith("gpt"):
            return os.getenv("OPENAI_API_KEY") is not None
        # For Anthropic models
        if self.model.startswith("claude"):
            return os.getenv("ANTHROPIC_API_KEY") is not None
        # For other models, assume available
        return True

    def _sanitize_error(self, error_msg: str) -> str:
        """Remove API keys and sensitive data from error messages.

        Args:
            error_msg: Original error message

        Returns:
            Sanitized error message with secrets redacted
        """
        # Redact OpenAI API keys (sk-...)
        sanitized = re.sub(
            r"sk-[a-zA-Z0-9]{32,}",
            "sk-***REDACTED***",
            error_msg,
            flags=re.IGNORECASE,
        )

        # Redact Anthropic API keys (sk-ant-...)
        sanitized = re.sub(
            r"sk-ant-[a-zA-Z0-9\-]+",
            "sk-ant-***REDACTED***",
            sanitized,
            flags=re.IGNORECASE,
        )

        # Redact bearer tokens
        sanitized = re.sub(
            r"Bearer\s+[a-zA-Z0-9\-_.]+",
            "Bearer ***REDACTED***",
            sanitized,
            flags=re.IGNORECASE,
        )

        # Redact authorization headers
        return re.sub(
            r"Authorization:\s*[^\s]+",
            "Authorization: ***REDACTED***",
            sanitized,
            flags=re.IGNORECASE,
        )

    # Legacy method for backward compatibility with ticket-05 (generator)
    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T:
        """Generate structured output from LLM (legacy method).

        This method maintains backward compatibility with the synthetic data generator
        from ticket-05. New code should use `complete()` instead.

        Args:
            system_prompt: System message defining the task
            user_prompt: User message with specific request
            response_model: Pydantic model for structured output

        Returns:
            Pydantic model instance with LLM response

        Raises:
            RuntimeError: If all retry attempts fail (with sanitized error message)
        """
        response = await self.complete(
            prompt=user_prompt, response_model=response_model, system_prompt=system_prompt
        )
        return response.content
