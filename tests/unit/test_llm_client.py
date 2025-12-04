"""Tests for LLM client implementation."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import BaseModel, Field

from akr_evals.llm.client import LLMClient, LLMResponse, get_instructor_client


class SampleResponse(BaseModel):
    """Sample Pydantic model for testing."""

    answer: str = Field(..., description="Answer text")
    score: float = Field(..., ge=0.0, le=1.0, description="Confidence score")


class TestGetInstructorClient:
    """Tests for get_instructor_client function."""

    def test_get_instructor_client_returns_client(self) -> None:
        """Verify get_instructor_client returns an Instructor instance."""
        client = get_instructor_client()
        assert client is not None
        # Verify it's cached (same instance on second call)
        client2 = get_instructor_client()
        assert client is client2


class TestLLMResponse:
    """Tests for LLMResponse model."""

    def test_llm_response_creation(self) -> None:
        """Verify LLMResponse can be created with all fields."""
        response = LLMResponse(
            content={"test": "data"},
            input_tokens=100,
            output_tokens=50,
            cost_usd=0.001,
            model="gpt-4o",
        )

        assert response.content == {"test": "data"}
        assert response.input_tokens == 100
        assert response.output_tokens == 50
        assert response.cost_usd == 0.001
        assert response.model == "gpt-4o"


class TestLLMClient:
    """Tests for LLMClient implementation."""

    def test_llm_client_initialization_defaults(self) -> None:
        """Verify LLMClient loads defaults from config."""
        client = LLMClient()

        assert client.model == "gpt-4o"  # From config default
        assert client.temperature == 0.0  # From config default
        assert client.max_tokens is None
        assert client.max_retries == 3

    def test_llm_client_initialization_custom(self) -> None:
        """Verify LLMClient accepts custom parameters."""
        client = LLMClient(model="gpt-4o-mini", temperature=0.7, max_tokens=500, max_retries=5)

        assert client.model == "gpt-4o-mini"
        assert client.temperature == 0.7
        assert client.max_tokens == 500
        assert client.max_retries == 5

    def test_llm_client_pricing_table(self) -> None:
        """Verify LLMClient has pricing for common models."""
        client = LLMClient()

        # Check some common models
        assert "gpt-4o" in client.pricing
        assert "gpt-4o-mini" in client.pricing
        assert "claude-3-sonnet-20240229" in client.pricing
        assert "claude-3-5-sonnet-20241022" in client.pricing

        # Verify pricing structure
        gpt4o_pricing = client.pricing["gpt-4o"]
        assert "input" in gpt4o_pricing
        assert "output" in gpt4o_pricing
        assert gpt4o_pricing["input"] > 0
        assert gpt4o_pricing["output"] > 0

    def test_calculate_cost_gpt4o(self) -> None:
        """Test cost calculation for GPT-4o."""
        client = LLMClient(model="gpt-4o")

        # 1000 input tokens, 500 output tokens
        cost = client._calculate_cost(1000, 500)

        # Expected: (1000/1000 * 0.0025) + (500/1000 * 0.01) = 0.0025 + 0.005 = 0.0075
        assert cost == pytest.approx(0.0075, abs=0.0001)

    def test_calculate_cost_claude(self) -> None:
        """Test cost calculation for Claude."""
        client = LLMClient(model="claude-3-sonnet-20240229")

        # 500 input tokens, 250 output tokens
        cost = client._calculate_cost(500, 250)

        # Expected: (500/1000 * 0.003) + (250/1000 * 0.015) = 0.0015 + 0.00375 = 0.00525
        assert cost == pytest.approx(0.00525, abs=0.0001)

    def test_calculate_cost_unknown_model_defaults_to_gpt4o(self) -> None:
        """Test cost calculation for unknown model defaults to gpt-4o pricing."""
        client = LLMClient(model="unknown-model")

        cost = client._calculate_cost(1000, 500)

        # Should use gpt-4o pricing as default
        assert cost == pytest.approx(0.0075, abs=0.0001)

    @pytest.mark.asyncio
    async def test_complete_successful_call(self) -> None:
        """Test successful LLM completion with mocked response."""
        client = LLMClient(model="gpt-4o", temperature=0.0)

        # Mock the instructor client
        with patch("akr_evals.llm.client.get_instructor_client") as mock_get_client:
            # Create mock response
            mock_response = SampleResponse(answer="Test answer", score=0.95)
            mock_response._raw_response = MagicMock()
            mock_response._raw_response.usage = MagicMock()
            mock_response._raw_response.usage.prompt_tokens = 100
            mock_response._raw_response.usage.completion_tokens = 50

            # Mock the client
            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_client

            # Call complete
            response = await client.complete(prompt="Test prompt", response_model=SampleResponse)

            # Verify response
            assert isinstance(response, LLMResponse)
            assert response.content.answer == "Test answer"
            assert response.content.score == 0.95
            assert response.input_tokens == 100
            assert response.output_tokens == 50
            assert response.cost_usd > 0
            assert response.model == "gpt-4o"

            # Verify client was called correctly
            mock_client.chat.completions.create.assert_called_once()
            call_kwargs = mock_client.chat.completions.create.call_args.kwargs
            assert call_kwargs["model"] == "gpt-4o"
            assert call_kwargs["temperature"] == 0.0
            assert call_kwargs["response_model"] == SampleResponse

    @pytest.mark.asyncio
    async def test_complete_with_system_prompt(self) -> None:
        """Test LLM completion with system prompt."""
        client = LLMClient()

        with patch("akr_evals.llm.client.get_instructor_client") as mock_get_client:
            mock_response = SampleResponse(answer="Test", score=0.9)
            mock_response._raw_response = MagicMock()
            mock_response._raw_response.usage = MagicMock()
            mock_response._raw_response.usage.prompt_tokens = 50
            mock_response._raw_response.usage.completion_tokens = 25

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_client

            await client.complete(
                prompt="User prompt",
                response_model=SampleResponse,
                system_prompt="You are a helpful assistant",
            )

            # Verify messages include system prompt
            call_kwargs = mock_client.chat.completions.create.call_args.kwargs
            messages = call_kwargs["messages"]
            assert len(messages) == 2
            assert messages[0]["role"] == "system"
            assert messages[0]["content"] == "You are a helpful assistant"
            assert messages[1]["role"] == "user"
            assert messages[1]["content"] == "User prompt"

    @pytest.mark.asyncio
    async def test_complete_retry_on_failure(self) -> None:
        """Test that complete retries on failure with exponential backoff."""
        client = LLMClient(max_retries=3)

        with (
            patch("akr_evals.llm.client.get_instructor_client") as mock_get_client,
            patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep,
        ):
            # First two attempts fail, third succeeds
            mock_response = SampleResponse(answer="Success", score=0.9)
            mock_response._raw_response = MagicMock()
            mock_response._raw_response.usage = MagicMock()
            mock_response._raw_response.usage.prompt_tokens = 50
            mock_response._raw_response.usage.completion_tokens = 25

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(
                side_effect=[
                    Exception("First failure"),
                    Exception("Second failure"),
                    mock_response,
                ]
            )
            mock_get_client.return_value = mock_client

            response = await client.complete(prompt="Test", response_model=SampleResponse)

            # Verify we got the response
            assert response.content.answer == "Success"

            # Verify retries with exponential backoff
            assert mock_client.chat.completions.create.call_count == 3
            assert mock_sleep.call_count == 2
            # First backoff: 2^0 = 1 second
            # Second backoff: 2^1 = 2 seconds
            assert mock_sleep.call_args_list[0][0][0] == 1
            assert mock_sleep.call_args_list[1][0][0] == 2

    @pytest.mark.asyncio
    async def test_complete_fails_after_max_retries(self) -> None:
        """Test that complete raises RuntimeError after max retries."""
        client = LLMClient(max_retries=2)

        with (
            patch("akr_evals.llm.client.get_instructor_client") as mock_get_client,
            patch("asyncio.sleep", new_callable=AsyncMock),
        ):
            # All attempts fail
            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(side_effect=Exception("API Error"))
            mock_get_client.return_value = mock_client

            with pytest.raises(RuntimeError, match="LLM call failed after 2 retries"):
                await client.complete(prompt="Test", response_model=SampleResponse)

            # Verify it tried max_retries times
            assert mock_client.chat.completions.create.call_count == 2

    @pytest.mark.asyncio
    async def test_complete_fallback_token_estimation(self) -> None:
        """Test that complete falls back to token estimation if usage not available."""
        client = LLMClient()

        with patch("akr_evals.llm.client.get_instructor_client") as mock_get_client:
            # Mock response without _raw_response (no usage info)
            mock_response = SampleResponse(answer="Test", score=0.9)

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_client

            response = await client.complete(
                prompt="This is a test prompt with some words",
                response_model=SampleResponse,
            )

            # Verify fallback estimation was used
            assert response.input_tokens > 0  # Estimated
            assert response.output_tokens == 100  # Conservative estimate
            assert response.cost_usd > 0  # Cost calculated from estimates

    def test_check_api_key_openai(self) -> None:
        """Test API key check for OpenAI models."""
        client = LLMClient(model="gpt-4o")

        with patch.dict("os.environ", {"OPENAI_API_KEY": "sk-test123"}, clear=True):
            assert client.check_api_key() is True

        with patch.dict("os.environ", {}, clear=True):
            assert client.check_api_key() is False

    def test_check_api_key_anthropic(self) -> None:
        """Test API key check for Anthropic models."""
        client = LLMClient(model="claude-3-sonnet-20240229")

        with patch.dict("os.environ", {"ANTHROPIC_API_KEY": "sk-ant-test123"}, clear=True):
            assert client.check_api_key() is True

        with patch.dict("os.environ", {}, clear=True):
            assert client.check_api_key() is False

    def test_check_api_key_unknown_model(self) -> None:
        """Test API key check for unknown models (assumes available)."""
        client = LLMClient(model="unknown-model")

        # Unknown models assumed to be available
        assert client.check_api_key() is True

    def test_sanitize_error_openai_key(self) -> None:
        """Test sanitization of OpenAI API keys in error messages."""
        client = LLMClient()

        error_msg = "API Error: Invalid key sk-abc123def456ghi789jkl012mno345pqr"
        sanitized = client._sanitize_error(error_msg)

        assert "sk-abc123def456ghi789jkl012mno345pqr" not in sanitized
        assert "sk-***REDACTED***" in sanitized

    def test_sanitize_error_anthropic_key(self) -> None:
        """Test sanitization of Anthropic API keys in error messages."""
        client = LLMClient()

        error_msg = "Auth failed: sk-ant-api03-abc123-def456"
        sanitized = client._sanitize_error(error_msg)

        assert "sk-ant-api03-abc123-def456" not in sanitized
        assert "sk-ant-***REDACTED***" in sanitized

    def test_sanitize_error_bearer_token(self) -> None:
        """Test sanitization of bearer tokens in error messages."""
        client = LLMClient()

        error_msg = "Unauthorized: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"
        sanitized = client._sanitize_error(error_msg)

        assert "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" not in sanitized
        assert "Bearer ***REDACTED***" in sanitized

    def test_sanitize_error_authorization_header(self) -> None:
        """Test sanitization of authorization headers in error messages."""
        client = LLMClient()

        error_msg = "Request failed: Authorization: Bearer secret-token-123"
        sanitized = client._sanitize_error(error_msg)

        assert "secret-token-123" not in sanitized
        assert "Authorization: ***REDACTED***" in sanitized

    @pytest.mark.asyncio
    async def test_generate_structured_legacy_method(self) -> None:
        """Test legacy generate_structured method for backward compatibility."""
        client = LLMClient()

        with patch("akr_evals.llm.client.get_instructor_client") as mock_get_client:
            mock_response = SampleResponse(answer="Legacy test", score=0.85)
            mock_response._raw_response = MagicMock()
            mock_response._raw_response.usage = MagicMock()
            mock_response._raw_response.usage.prompt_tokens = 50
            mock_response._raw_response.usage.completion_tokens = 25

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_client

            # Call legacy method
            result = await client.generate_structured(
                system_prompt="System", user_prompt="User", response_model=SampleResponse
            )

            # Verify it returns just the content (not LLMResponse)
            assert isinstance(result, SampleResponse)
            assert result.answer == "Legacy test"
            assert result.score == 0.85

    # SECURITY TESTS

    def test_security_invalid_max_retries_negative(self) -> None:
        """SECURITY: Test that negative max_retries is rejected."""
        with pytest.raises(ValueError, match="max_retries must be non-negative"):
            LLMClient(max_retries=-1)

    def test_security_invalid_max_prompt_length_zero(self) -> None:
        """SECURITY: Test that zero max_prompt_length is rejected."""
        with pytest.raises(ValueError, match="max_prompt_length must be positive"):
            LLMClient(max_prompt_length=0)

    def test_security_invalid_max_prompt_length_negative(self) -> None:
        """SECURITY: Test that negative max_prompt_length is rejected."""
        with pytest.raises(ValueError, match="max_prompt_length must be positive"):
            LLMClient(max_prompt_length=-100)

    @pytest.mark.asyncio
    async def test_security_prompt_length_validation(self) -> None:
        """SECURITY: Test that excessively long prompts are rejected."""
        client = LLMClient(max_prompt_length=100)

        # Create a prompt that exceeds the limit
        long_prompt = "x" * 101

        with pytest.raises(ValueError, match="Prompt length .* exceeds maximum"):
            await client.complete(prompt=long_prompt, response_model=SampleResponse)

    @pytest.mark.asyncio
    async def test_security_system_prompt_length_validation(self) -> None:
        """SECURITY: Test that excessively long system prompts are rejected."""
        client = LLMClient(max_prompt_length=100)

        # Create a system prompt that exceeds the limit
        long_system_prompt = "y" * 101

        with pytest.raises(ValueError, match="System prompt length .* exceeds maximum"):
            await client.complete(
                prompt="Short prompt",
                response_model=SampleResponse,
                system_prompt=long_system_prompt,
            )

    @pytest.mark.asyncio
    async def test_security_prompt_at_exact_limit(self) -> None:
        """SECURITY: Test that prompts at exact limit are accepted."""
        client = LLMClient(max_prompt_length=100)

        with patch("akr_evals.llm.client.get_instructor_client") as mock_get_client:
            mock_response = SampleResponse(answer="Test", score=0.9)
            mock_response._raw_response = MagicMock()
            mock_response._raw_response.usage = MagicMock()
            mock_response._raw_response.usage.prompt_tokens = 50
            mock_response._raw_response.usage.completion_tokens = 25

            mock_client = AsyncMock()
            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_client

            # Prompt exactly at limit should succeed
            prompt_at_limit = "x" * 100
            response = await client.complete(prompt=prompt_at_limit, response_model=SampleResponse)

            assert response.content.answer == "Test"

    def test_security_sanitize_error_multiple_keys(self) -> None:
        """SECURITY: Test sanitization handles multiple API keys in same message."""
        client = LLMClient()

        error_msg = "Error: sk-abc123def456ghi789jkl012mno345pqr and sk-ant-api03-xyz789"
        sanitized = client._sanitize_error(error_msg)

        # Both keys should be redacted
        assert "sk-abc123def456ghi789jkl012mno345pqr" not in sanitized
        assert "sk-ant-api03-xyz789" not in sanitized
        assert "sk-***REDACTED***" in sanitized
        assert "sk-ant-***REDACTED***" in sanitized

    def test_security_sanitize_error_case_insensitive(self) -> None:
        """SECURITY: Test sanitization is case-insensitive."""
        client = LLMClient()

        # Mixed case API key
        error_msg = "Error with SK-ABC123DEF456GHI789JKL012MNO345PQR"
        sanitized = client._sanitize_error(error_msg)

        assert "SK-ABC123DEF456GHI789JKL012MNO345PQR" not in sanitized
        assert "sk-***REDACTED***" in sanitized
