"""Configuration management using Pydantic Settings with YAML and environment variable support."""

import os
from pathlib import Path
from typing import Annotated, Any

import yaml
from pydantic import BaseModel, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class EvaluationConfig(BaseModel):
    """Configuration for evaluation execution."""

    judge_model: Annotated[str, Field(description="LLM model for judge evaluations")] = "gpt-4o"
    temperature: Annotated[
        float, Field(ge=0.0, le=2.0, description="Temperature for LLM judge (0.0-2.0)")
    ] = 0.0
    concurrency: Annotated[
        int, Field(ge=1, le=100, description="Number of parallel evaluation workers")
    ] = 5
    timeout_seconds: Annotated[int, Field(gt=0, description="Timeout per test case in seconds")] = (
        30
    )

    # Evaluator weights for composite scoring (must sum to 1.0)
    weight_route: Annotated[
        float, Field(ge=0.0, le=1.0, description="Weight for route evaluator")
    ] = 0.20
    weight_entity: Annotated[
        float, Field(ge=0.0, le=1.0, description="Weight for entity evaluator")
    ] = 0.15
    weight_latency: Annotated[
        float, Field(ge=0.0, le=1.0, description="Weight for latency evaluator")
    ] = 0.05
    weight_llm_judge: Annotated[
        float, Field(ge=0.0, le=1.0, description="Weight for LLM judge evaluator")
    ] = 0.60


class ThresholdsConfig(BaseModel):
    """Thresholds for evaluation pass/fail criteria."""

    min_accuracy: Annotated[
        float, Field(ge=0.0, le=1.0, description="Minimum accuracy score (0.0-1.0)")
    ] = 0.7
    min_completeness: Annotated[
        float, Field(ge=0.0, le=1.0, description="Minimum completeness score (0.0-1.0)")
    ] = 0.6
    min_helpfulness: Annotated[
        float, Field(ge=0.0, le=1.0, description="Minimum helpfulness score (0.0-1.0)")
    ] = 0.7
    max_latency_ms: Annotated[int, Field(gt=0, description="Maximum acceptable latency in ms")] = (
        2000
    )


class MockAKRConfig(BaseModel):
    """Configuration for mock AKR server."""

    default_mode: Annotated[
        str, Field(pattern="^(good|degraded|broken)$", description="Default quality mode")
    ] = "good"
    port: Annotated[int, Field(ge=1024, le=65535, description="Port for mock server")] = 8080


class DatabaseConfig(BaseModel):
    """Configuration for DuckDB database."""

    path: Annotated[str, Field(description="Path to DuckDB database file")] = (
        "data/akr-evals.duckdb"
    )


class LangfuseConfig(BaseModel):
    """Configuration for LangFuse observability."""

    enabled: Annotated[bool, Field(description="Enable LangFuse tracing")] = True
    public_key: Annotated[str | None, Field(description="LangFuse public key")] = None
    secret_key: Annotated[str | None, Field(description="LangFuse secret key")] = None


class DashboardConfig(BaseModel):
    """Configuration for Streamlit dashboard."""

    show_static_pages: Annotated[
        bool,
        Field(description="Show educational pages (Executive Summary, etc.)"),
    ] = False  # Hidden by default - dashboard focuses on data visualization


class Settings(BaseSettings):
    """Root configuration settings combining all sub-configurations.

    Configuration is loaded in the following precedence order (highest to lowest):
    1. Prefixed environment variables (AKR_EVALS_* prefix)
    2. Unprefixed environment variables (OPENAI_API_KEY, LANGFUSE_*, etc.)
    3. YAML configuration file (for non-sensitive settings)
    4. Model default values

    API keys are ONLY loaded from environment variables (never from YAML).
    Both prefixed (AKR_EVALS_OPENAI_API_KEY) and unprefixed (OPENAI_API_KEY)
    environment variable names are supported for API keys.
    """

    model_config = SettingsConfigDict(
        env_prefix="AKR_EVALS_",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="ignore",
    )

    evaluation: EvaluationConfig = Field(default_factory=EvaluationConfig)
    thresholds: ThresholdsConfig = Field(default_factory=ThresholdsConfig)
    mock_akr: MockAKRConfig = Field(default_factory=MockAKRConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    langfuse: LangfuseConfig = Field(default_factory=LangfuseConfig)
    dashboard: DashboardConfig = Field(default_factory=DashboardConfig)

    # API keys - ONLY from environment variables
    openai_api_key: Annotated[str | None, Field(description="OpenAI API key")] = None
    anthropic_api_key: Annotated[str | None, Field(description="Anthropic API key")] = None
    langfuse_public_key: Annotated[str | None, Field(description="LangFuse public key")] = None
    langfuse_secret_key: Annotated[str | None, Field(description="LangFuse secret key")] = None

    @model_validator(mode='after')
    def load_unprefixed_api_keys(self) -> 'Settings':
        """Load API keys from standard unprefixed env vars if prefixed not set.

        This allows users to use industry-standard env var names:
        - OPENAI_API_KEY (standard) or AKR_EVALS_OPENAI_API_KEY (app-specific)
        - ANTHROPIC_API_KEY (standard) or AKR_EVALS_ANTHROPIC_API_KEY (app-specific)
        - LANGFUSE_PUBLIC_KEY (standard) or AKR_EVALS_LANGFUSE_PUBLIC_KEY (app-specific)
        - LANGFUSE_SECRET_KEY (standard) or AKR_EVALS_LANGFUSE_SECRET_KEY (app-specific)

        Precedence:
        1. Prefixed env vars (AKR_EVALS_*) take priority
        2. Unprefixed env vars (OPENAI_API_KEY) used as fallback
        """
        # OpenAI API Key
        if self.openai_api_key is None:
            unprefixed = os.getenv("OPENAI_API_KEY")
            if unprefixed:
                self.openai_api_key = unprefixed

        # Anthropic API Key
        if self.anthropic_api_key is None:
            unprefixed = os.getenv("ANTHROPIC_API_KEY")
            if unprefixed:
                self.anthropic_api_key = unprefixed

        # LangFuse Public Key
        if self.langfuse_public_key is None:
            unprefixed = os.getenv("LANGFUSE_PUBLIC_KEY")
            if unprefixed:
                self.langfuse_public_key = unprefixed

        # LangFuse Secret Key
        if self.langfuse_secret_key is None:
            unprefixed = os.getenv("LANGFUSE_SECRET_KEY")
            if unprefixed:
                self.langfuse_secret_key = unprefixed

        return self

    @classmethod
    def from_yaml(cls, yaml_path: Path) -> "Settings":
        """Load settings from YAML file with environment variable overrides.

        Args:
            yaml_path: Path to YAML configuration file

        Returns:
            Settings instance with merged configuration

        Note:
            Environment variables take precedence over YAML values.
            API keys (openai_api_key, anthropic_api_key) are only loaded from environment.
        """
        if not yaml_path.exists():
            # If no YAML file, use defaults + env vars
            return cls()

        with yaml_path.open("r") as f:
            yaml_data = yaml.safe_load(f)

        if yaml_data is None:
            yaml_data = {}

        # Merge YAML data with environment variables
        # Environment variables take precedence
        merged_data = cls._merge_with_env(yaml_data)

        return cls(**merged_data)

    @classmethod
    def _merge_with_env(cls, yaml_data: dict[str, Any]) -> dict[str, Any]:
        """Merge YAML data with environment variables, with env taking precedence.

        Args:
            yaml_data: Data loaded from YAML file

        Returns:
            Merged dictionary with environment variable overrides

        Note:
            API keys are NEVER loaded from YAML for security.
            They are only accepted from environment variables.
        """
        merged = yaml_data.copy()
        prefix = "AKR_EVALS_"

        # SECURITY: Remove API keys from YAML data (env-only)
        merged.pop("openai_api_key", None)
        merged.pop("anthropic_api_key", None)
        merged.pop("langfuse_public_key", None)
        merged.pop("langfuse_secret_key", None)

        # Handle nested configuration with double underscore delimiter
        for key, value in os.environ.items():
            if not key.startswith(prefix):
                continue

            # Remove prefix
            config_key = key[len(prefix) :].lower()

            # Handle nested keys (e.g., EVALUATION__JUDGE_MODEL)
            if "__" in config_key:
                parts = config_key.split("__")
                if len(parts) == 2:
                    section, field = parts
                    if section not in merged:
                        merged[section] = {}
                    # Convert string values to appropriate types
                    merged[section][field] = cls._convert_value(value)
            else:
                # Top-level keys (e.g., OPENAI_API_KEY)
                merged[config_key] = value

        return merged

    @staticmethod
    def _convert_value(value: str) -> bool | int | float | str:
        """Convert string environment variable to appropriate Python type.

        Args:
            value: String value from environment variable

        Returns:
            Converted value (bool, int, float, or str)
        """
        # Try boolean
        if value.lower() in ("true", "false"):
            return value.lower() == "true"

        # Try int
        try:
            return int(value)
        except ValueError:
            pass

        # Try float
        try:
            return float(value)
        except ValueError:
            pass

        # Return as string
        return value


def load_config(path: Path | None = None) -> Settings:
    """Load configuration from YAML file with environment variable overrides.

    Args:
        path: Path to YAML config file. If None, uses config/default.yaml

    Returns:
        Settings instance with merged configuration
    """
    if path is None:
        path = Path("config/default.yaml")

    return Settings.from_yaml(path)
