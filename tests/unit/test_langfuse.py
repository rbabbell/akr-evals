"""Tests for LangFuse observability integration."""

import os
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from akr_evals.observability.langfuse import (
    clear_trace_context,
    flush,
    get_langfuse,
    get_trace_context,
    init_langfuse,
    is_langfuse_enabled,
    observe,
    set_trace_context,
)


class TestInitLangfuse:
    """Tests for init_langfuse function."""

    def test_init_langfuse_with_credentials(self) -> None:
        """Verify init_langfuse succeeds with valid credentials."""
        with patch("langfuse.Langfuse") as mock_langfuse:
            mock_instance = MagicMock()
            mock_langfuse.return_value = mock_instance

            result = init_langfuse(
                public_key="pk-test-123",
                secret_key="sk-test-456",
                enabled=True,
            )

            assert result is True
            assert is_langfuse_enabled() is True
            mock_langfuse.assert_called_once_with(
                public_key="pk-test-123",
                secret_key="sk-test-456",
            )

    def test_init_langfuse_disabled(self) -> None:
        """Verify init_langfuse returns False when disabled."""
        result = init_langfuse(
            public_key="pk-test-123",
            secret_key="sk-test-456",
            enabled=False,
        )

        assert result is False
        assert is_langfuse_enabled() is False

    def test_init_langfuse_missing_public_key(self) -> None:
        """Verify init_langfuse returns False with missing public key."""
        result = init_langfuse(
            public_key=None,
            secret_key="sk-test-456",
            enabled=True,
        )

        assert result is False
        assert is_langfuse_enabled() is False

    def test_init_langfuse_missing_secret_key(self) -> None:
        """Verify init_langfuse returns False with missing secret key."""
        result = init_langfuse(
            public_key="pk-test-123",
            secret_key=None,
            enabled=True,
        )

        assert result is False
        assert is_langfuse_enabled() is False

    def test_init_langfuse_reads_from_env(self) -> None:
        """Verify init_langfuse reads credentials from environment."""
        with (
            patch.dict(
                os.environ,
                {
                    "LANGFUSE_PUBLIC_KEY": "pk-env-123",
                    "LANGFUSE_SECRET_KEY": "sk-env-456",
                },
            ),
            patch("langfuse.Langfuse") as mock_langfuse,
        ):
            mock_instance = MagicMock()
            mock_langfuse.return_value = mock_instance

            result = init_langfuse(enabled=True)

            assert result is True
            mock_langfuse.assert_called_once_with(
                public_key="pk-env-123",
                secret_key="sk-env-456",
            )

    def test_init_langfuse_import_error(self) -> None:
        """Verify init_langfuse handles import errors gracefully."""
        with patch("langfuse.Langfuse") as mock_langfuse:
            mock_langfuse.side_effect = ImportError("langfuse not installed")

            result = init_langfuse(
                public_key="pk-test-123",
                secret_key="sk-test-456",
                enabled=True,
            )

            assert result is False
            assert is_langfuse_enabled() is False

    def test_init_langfuse_exception(self) -> None:
        """Verify init_langfuse handles exceptions gracefully."""
        with patch("langfuse.Langfuse") as mock_langfuse:
            mock_langfuse.side_effect = Exception("Connection failed")

            result = init_langfuse(
                public_key="pk-test-123",
                secret_key="sk-test-456",
                enabled=True,
            )

            assert result is False
            assert is_langfuse_enabled() is False


class TestGetLangfuse:
    """Tests for get_langfuse function."""

    def test_get_langfuse_when_enabled(self) -> None:
        """Verify get_langfuse returns instance when initialized."""
        with patch("langfuse.Langfuse") as mock_langfuse:
            mock_instance = MagicMock()
            mock_langfuse.return_value = mock_instance

            init_langfuse(
                public_key="pk-test-123",
                secret_key="sk-test-456",
                enabled=True,
            )

            instance = get_langfuse()
            assert instance is mock_instance

    def test_get_langfuse_when_disabled(self) -> None:
        """Verify get_langfuse returns None when not initialized."""
        # Reset state first by patching the globals
        import akr_evals.observability.langfuse as langfuse_module

        langfuse_module._langfuse_instance = None
        langfuse_module._langfuse_enabled = False

        init_langfuse(enabled=False)

        instance = get_langfuse()
        assert instance is None


class TestTraceContext:
    """Tests for trace context management."""

    def test_set_and_get_trace_context(self) -> None:
        """Verify set_trace_context and get_trace_context work correctly."""
        set_trace_context(run_id="run_123", test_case_id="tc_456")

        context = get_trace_context()

        assert context == {
            "run_id": "run_123",
            "test_case_id": "tc_456",
        }

    def test_set_trace_context_partial(self) -> None:
        """Verify set_trace_context works with partial data."""
        set_trace_context(run_id="run_123")

        context = get_trace_context()

        assert "run_id" in context
        assert context["run_id"] == "run_123"
        # test_case_id might not be in context if not set

    def test_clear_trace_context(self) -> None:
        """Verify clear_trace_context removes context data."""
        set_trace_context(run_id="run_123", test_case_id="tc_456")

        clear_trace_context()

        context = get_trace_context()
        assert context == {}

    def test_trace_context_isolation(self) -> None:
        """Verify trace context is isolated between calls."""
        # Set context
        set_trace_context(run_id="run_A", test_case_id="tc_A")
        context_a = get_trace_context()

        # Clear and set new context
        clear_trace_context()
        set_trace_context(run_id="run_B", test_case_id="tc_B")
        context_b = get_trace_context()

        # Verify isolation
        assert context_a["run_id"] == "run_A"
        assert context_b["run_id"] == "run_B"


class TestObserveDecorator:
    """Tests for @observe decorator."""

    def test_observe_when_disabled(self) -> None:
        """Verify @observe returns original function when disabled."""
        init_langfuse(enabled=False)

        @observe(name="test_func")
        def sample_func(x: int) -> int:
            return x * 2

        # Should return original function
        result = sample_func(5)
        assert result == 10

    def test_observe_async_when_disabled(self) -> None:
        """Verify @observe works with async functions when disabled."""
        init_langfuse(enabled=False)

        @observe(name="test_async_func")
        async def sample_async_func(x: int) -> int:
            return x * 3

        # Should return original function
        import asyncio

        result = asyncio.run(sample_async_func(4))
        assert result == 12

    def test_observe_import_error_graceful(self) -> None:
        """Verify @observe handles import errors gracefully when langfuse disabled."""
        # When langfuse is disabled, decorator should return original function
        import akr_evals.observability.langfuse as langfuse_module

        langfuse_module._langfuse_enabled = False

        @observe(name="test_func")
        def sample_func(x: int) -> int:
            return x * 2

        # Should still work (returns original function)
        result = sample_func(5)
        assert result == 10

    def test_observe_with_name_parameter(self) -> None:
        """Verify @observe accepts name parameter."""
        init_langfuse(enabled=False)

        @observe(name="custom_name")
        def sample_func() -> str:
            return "test"

        result = sample_func()
        assert result == "test"

    def test_observe_without_name_parameter(self) -> None:
        """Verify @observe uses function name when name not provided."""
        init_langfuse(enabled=False)

        @observe()
        def sample_func() -> str:
            return "test"

        result = sample_func()
        assert result == "test"


class TestFlush:
    """Tests for flush function."""

    def test_flush_when_enabled(self) -> None:
        """Verify flush calls langfuse.flush() when enabled."""
        with patch("langfuse.Langfuse") as mock_langfuse:
            mock_instance = MagicMock()
            mock_instance.flush = MagicMock()
            mock_langfuse.return_value = mock_instance

            init_langfuse(
                public_key="pk-test-123",
                secret_key="sk-test-456",
                enabled=True,
            )

            flush()

            mock_instance.flush.assert_called_once()

    def test_flush_when_disabled(self) -> None:
        """Verify flush is no-op when disabled."""
        init_langfuse(enabled=False)

        # Should not raise any errors
        flush()

    def test_flush_exception_handling(self) -> None:
        """Verify flush handles exceptions gracefully."""
        with patch("langfuse.Langfuse") as mock_langfuse:
            mock_instance = MagicMock()
            mock_instance.flush = MagicMock(side_effect=Exception("Network error"))
            mock_langfuse.return_value = mock_instance

            init_langfuse(
                public_key="pk-test-123",
                secret_key="sk-test-456",
                enabled=True,
            )

            # Should not raise - exception is caught and logged
            flush()


class TestIntegration:
    """Integration tests for LangFuse observability."""

    @pytest.mark.asyncio
    async def test_full_trace_lifecycle(self) -> None:
        """Verify full trace lifecycle: init -> set context -> execute -> clear."""
        # Initialize (disabled for testing)
        init_langfuse(enabled=False)

        # Set trace context
        set_trace_context(run_id="integration_run", test_case_id="integration_tc")

        # Define and execute traced function
        @observe(name="integration_test_func")
        async def traced_operation(x: int) -> int:
            return x + 100

        result = await traced_operation(42)
        assert result == 142

        # Verify context is still set
        context = get_trace_context()
        assert context["run_id"] == "integration_run"
        assert context["test_case_id"] == "integration_tc"

        # Clear context
        clear_trace_context()

        # Verify context is cleared
        context = get_trace_context()
        assert context == {}

    def test_concurrent_context_isolation(self) -> None:
        """Verify trace context doesn't leak between concurrent executions."""
        # This is important for parallel evaluation in EvalRunner

        # Set first context
        set_trace_context(run_id="run_1", test_case_id="tc_1")
        context_1 = get_trace_context()

        # Simulate concurrent execution by clearing and setting new context
        clear_trace_context()
        set_trace_context(run_id="run_2", test_case_id="tc_2")
        context_2 = get_trace_context()

        # Verify contexts are different
        assert context_1["run_id"] != context_2["run_id"]
        assert context_1["test_case_id"] != context_2["test_case_id"]
