"""LangFuse observability integration for tracing LLM calls."""

import os
from contextvars import ContextVar
from typing import Any

import structlog

logger = structlog.get_logger()

# Global LangFuse instance (initialized once)
_langfuse_instance = None
_langfuse_enabled = False

# Context variables for trace metadata
_run_id_context: ContextVar[str | None] = ContextVar("run_id", default=None)
_test_case_id_context: ContextVar[str | None] = ContextVar("test_case_id", default=None)


def init_langfuse(
    public_key: str | None = None,
    secret_key: str | None = None,
    enabled: bool = True,
) -> bool:
    """Initialize LangFuse with credentials from environment or parameters.

    Args:
        public_key: LangFuse public key (defaults to LANGFUSE_PUBLIC_KEY env var)
        secret_key: LangFuse secret key (defaults to LANGFUSE_SECRET_KEY env var)
        enabled: Whether to enable tracing (default: True)

    Returns:
        True if LangFuse was initialized successfully, False otherwise

    Note:
        If keys are not provided or LangFuse fails to initialize,
        tracing will be disabled gracefully with a warning log.
    """
    global _langfuse_instance, _langfuse_enabled

    # Check if disabled explicitly
    if not enabled:
        logger.info("langfuse_disabled", reason="explicitly disabled in config")
        _langfuse_enabled = False
        return False

    # Try to get keys from environment if not provided
    public_key = public_key or os.getenv("LANGFUSE_PUBLIC_KEY")
    secret_key = secret_key or os.getenv("LANGFUSE_SECRET_KEY")

    # If keys are missing, disable gracefully
    if not public_key or not secret_key:
        logger.warning(
            "langfuse_disabled",
            reason="missing credentials",
            message=(
                "LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY not found. "
                "Tracing will be disabled. Set these environment variables to enable."
            ),
        )
        _langfuse_enabled = False
        return False

    # Try to initialize LangFuse
    try:
        from langfuse import Langfuse

        _langfuse_instance = Langfuse(
            public_key=public_key,
            secret_key=secret_key,
        )
        _langfuse_enabled = True

        host = (
            _langfuse_instance.client.base_url
            if hasattr(_langfuse_instance, "client")
            else "default"
        )
        logger.info(
            "langfuse_initialized",
            message="LangFuse tracing enabled",
            host=host,
        )
        return True

    except Exception as e:
        logger.warning(
            "langfuse_init_failed",
            error=str(e),
            error_type=type(e).__name__,
            message="Failed to initialize LangFuse. Tracing will be disabled.",
        )
        _langfuse_enabled = False
        return False


def is_langfuse_enabled() -> bool:
    """Check if LangFuse tracing is enabled.

    Returns:
        True if LangFuse is initialized and enabled, False otherwise
    """
    return _langfuse_enabled


def get_langfuse() -> Any | None:  # noqa: ANN401
    """Get the global LangFuse instance.

    Returns:
        LangFuse instance if initialized, None otherwise
    """
    return _langfuse_instance


def set_trace_context(run_id: str | None = None, test_case_id: str | None = None) -> None:
    """Set trace context for current execution.

    Args:
        run_id: Evaluation run ID to include in traces
        test_case_id: Test case ID to include in traces

    Note:
        This sets context variables that will be included in all traces
        within the current async context. Call at the start of each test case.
    """
    if run_id is not None:
        _run_id_context.set(run_id)
    if test_case_id is not None:
        _test_case_id_context.set(test_case_id)

    if _langfuse_enabled:
        logger.debug(
            "trace_context_set",
            run_id=run_id,
            test_case_id=test_case_id,
        )


def get_trace_context() -> dict[str, str]:
    """Get current trace context metadata.

    Returns:
        Dictionary with run_id and test_case_id (if set)
    """
    context = {}

    run_id = _run_id_context.get()
    if run_id is not None:
        context["run_id"] = run_id

    test_case_id = _test_case_id_context.get()
    if test_case_id is not None:
        context["test_case_id"] = test_case_id

    return context


def clear_trace_context() -> None:
    """Clear trace context.

    Note:
        Call this after each test case to prevent context leakage.
    """
    _run_id_context.set(None)
    _test_case_id_context.set(None)


def observe(name: str | None = None, **kwargs: Any):  # noqa: ANN201, ANN401
    """Decorator to trace function execution with LangFuse.

    Args:
        name: Optional name for the trace (defaults to function name)
        **kwargs: Additional metadata to include in trace

    Returns:
        Decorator that traces the function if LangFuse is enabled,
        otherwise returns the original function unchanged.

    Usage:
        @observe(name="llm_judge_evaluate")
        async def evaluate(self, test_case, response):
            ...
    """
    def decorator(func):  # noqa: ANN001, ANN202
        # If LangFuse is disabled, return original function
        if not _langfuse_enabled:
            return func

        # Import here to avoid dependency if LangFuse not installed
        try:
            from langfuse.decorators import observe as langfuse_observe

            # Apply LangFuse decorator with trace context
            traced_func = langfuse_observe(name=name or func.__name__, **kwargs)(func)

            # Wrap to inject trace context
            if hasattr(func, "__wrapped__"):
                # Already wrapped (e.g., by another decorator)
                return traced_func

            async def async_wrapper(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
                # Inject trace context as metadata
                context = get_trace_context()
                if context and _langfuse_instance:
                    # Add context to current trace
                    try:
                        if hasattr(_langfuse_instance, "trace"):
                            _langfuse_instance.trace(metadata=context)
                    except Exception as e:
                        logger.debug("trace_context_injection_failed", error=str(e))

                return await traced_func(*args, **kwargs)

            def sync_wrapper(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
                # Inject trace context as metadata
                context = get_trace_context()
                if context and _langfuse_instance:
                    # Add context to current trace
                    try:
                        if hasattr(_langfuse_instance, "trace"):
                            _langfuse_instance.trace(metadata=context)
                    except Exception as e:
                        logger.debug("trace_context_injection_failed", error=str(e))

                return traced_func(*args, **kwargs)

            # Return appropriate wrapper based on function type
            import inspect

            if inspect.iscoroutinefunction(func):
                return async_wrapper
            return sync_wrapper

        except ImportError:
            # LangFuse not installed, return original function
            logger.debug("langfuse_decorator_unavailable", function=func.__name__)
            return func
        except Exception as e:
            # Any other error, log and return original function
            logger.warning(
                "langfuse_decorator_error",
                function=func.__name__,
                error=str(e),
            )
            return func

    return decorator


def flush() -> None:
    """Flush pending traces to LangFuse.

    Call this before program exit to ensure all traces are sent.
    """
    if _langfuse_enabled and _langfuse_instance:
        try:
            if hasattr(_langfuse_instance, "flush"):
                _langfuse_instance.flush()
                logger.debug("langfuse_flushed")
        except Exception as e:
            logger.warning("langfuse_flush_failed", error=str(e))
