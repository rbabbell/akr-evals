"""Simplified LLM client for synthetic data generation using Instructor + LiteLLM."""

import asyncio
import os
import re
from typing import TypeVar

import instructor
from litellm import acompletion
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMClient:
    """Simplified LLM client for structured outputs using Instructor + LiteLLM.

    This is a basic implementation for the synthetic data generator. A more
    comprehensive version will be implemented in ticket-11.

    Attributes:
        model: LLM model identifier (e.g., 'gpt-4o', 'claude-3-sonnet')
        temperature: Sampling temperature (0.0-1.0)
        max_retries: Maximum number of retry attempts on failure
    """

    def __init__(
        self,
        model: str = "gpt-4o",
        temperature: float = 0.7,
        max_retries: int = 3,
    ) -> None:
        """Initialize the LLM client.

        Args:
            model: LLM model identifier
            temperature: Sampling temperature
            max_retries: Maximum retry attempts
        """
        self.model = model
        self.temperature = temperature
        self.max_retries = max_retries
        self._client = instructor.from_litellm(acompletion)

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T:
        """Generate structured output from LLM.

        Args:
            system_prompt: System message defining the task
            user_prompt: User message with specific request
            response_model: Pydantic model for structured output

        Returns:
            Pydantic model instance with LLM response

        Raises:
            RuntimeError: If all retry attempts fail (with sanitized error message)
        """
        for attempt in range(self.max_retries):
            try:
                return await self._client.chat.completions.create(
                    model=self.model,
                    temperature=self.temperature,
                    response_model=response_model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                )
            except Exception as e:
                if attempt == self.max_retries - 1:
                    # Sanitize error message before re-raising
                    safe_message = self._sanitize_error(str(e))
                    raise RuntimeError(
                        f"LLM generation failed after {self.max_retries} attempts: {safe_message}"
                    ) from e
                # Exponential backoff
                await asyncio.sleep(2**attempt)
                continue

        # This should never be reached due to the raise above
        raise RuntimeError("Unexpected error in LLM generation")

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
