"""Tests for configuration management."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from akr_evals.core.config import (
    DatabaseConfig,
    EvaluationConfig,
    LangfuseConfig,
    MockAKRConfig,
    Settings,
    ThresholdsConfig,
    load_config,
)


class TestEvaluationConfig:
    """Tests for EvaluationConfig model."""

    def test_valid_config(self) -> None:
        """Test creating valid evaluation config."""
        config = EvaluationConfig(
            judge_model="gpt-4o",
            temperature=0.5,
            concurrency=20,
            timeout_seconds=60,
        )
        assert config.judge_model == "gpt-4o"
        assert config.temperature == 0.5
        assert config.concurrency == 20
        assert config.timeout_seconds == 60

    def test_defaults(self) -> None:
        """Test default values."""
        config = EvaluationConfig()
        assert config.judge_model == "gpt-4o"
        assert config.temperature == 0.0
        assert config.concurrency == 5
        assert config.timeout_seconds == 30

    def test_invalid_temperature(self) -> None:
        """Test invalid temperature range."""
        with pytest.raises(ValidationError):
            EvaluationConfig(temperature=-0.1)

        with pytest.raises(ValidationError):
            EvaluationConfig(temperature=2.1)

    def test_invalid_concurrency(self) -> None:
        """Test invalid concurrency range."""
        with pytest.raises(ValidationError):
            EvaluationConfig(concurrency=0)

        with pytest.raises(ValidationError):
            EvaluationConfig(concurrency=101)

    def test_invalid_timeout(self) -> None:
        """Test invalid timeout."""
        with pytest.raises(ValidationError):
            EvaluationConfig(timeout_seconds=0)

        with pytest.raises(ValidationError):
            EvaluationConfig(timeout_seconds=-10)


class TestThresholdsConfig:
    """Tests for ThresholdsConfig model."""

    def test_valid_config(self) -> None:
        """Test creating valid thresholds config."""
        config = ThresholdsConfig(
            min_accuracy=0.8,
            min_completeness=0.75,
            min_helpfulness=0.7,
            max_latency_ms=1500,
        )
        assert config.min_accuracy == 0.8
        assert config.min_completeness == 0.75
        assert config.min_helpfulness == 0.7
        assert config.max_latency_ms == 1500

    def test_defaults(self) -> None:
        """Test default values."""
        config = ThresholdsConfig()
        assert config.min_accuracy == 0.7
        assert config.min_completeness == 0.6
        assert config.min_helpfulness == 0.7
        assert config.max_latency_ms == 2000

    def test_invalid_scores(self) -> None:
        """Test invalid score ranges."""
        with pytest.raises(ValidationError):
            ThresholdsConfig(min_accuracy=-0.1)

        with pytest.raises(ValidationError):
            ThresholdsConfig(min_accuracy=1.1)

        with pytest.raises(ValidationError):
            ThresholdsConfig(min_completeness=1.5)

    def test_invalid_latency(self) -> None:
        """Test invalid latency."""
        with pytest.raises(ValidationError):
            ThresholdsConfig(max_latency_ms=0)

        with pytest.raises(ValidationError):
            ThresholdsConfig(max_latency_ms=-100)


class TestMockAKRConfig:
    """Tests for MockAKRConfig model."""

    def test_valid_config(self) -> None:
        """Test creating valid mock AKR config."""
        config = MockAKRConfig(default_mode="degraded", port=9000)
        assert config.default_mode == "degraded"
        assert config.port == 9000

    def test_defaults(self) -> None:
        """Test default values."""
        config = MockAKRConfig()
        assert config.default_mode == "good"
        assert config.port == 8080

    def test_valid_modes(self) -> None:
        """Test all valid modes."""
        for mode in ["good", "degraded", "broken"]:
            config = MockAKRConfig(default_mode=mode)
            assert config.default_mode == mode

    def test_invalid_mode(self) -> None:
        """Test invalid mode."""
        with pytest.raises(ValidationError):
            MockAKRConfig(default_mode="invalid")

    def test_invalid_port(self) -> None:
        """Test invalid port range."""
        with pytest.raises(ValidationError):
            MockAKRConfig(port=1023)  # Below 1024

        with pytest.raises(ValidationError):
            MockAKRConfig(port=65536)  # Above 65535


class TestDatabaseConfig:
    """Tests for DatabaseConfig model."""

    def test_valid_config(self) -> None:
        """Test creating valid database config."""
        config = DatabaseConfig(path="custom/path/db.duckdb")
        assert config.path == "custom/path/db.duckdb"

    def test_default(self) -> None:
        """Test default value."""
        config = DatabaseConfig()
        assert config.path == "data/akr-evals.duckdb"


class TestLangfuseConfig:
    """Tests for LangfuseConfig model."""

    def test_valid_config(self) -> None:
        """Test creating valid LangFuse config."""
        config = LangfuseConfig(
            enabled=True,
            public_key="pk-test",
            secret_key="sk-test",  # noqa: S106
        )
        assert config.enabled is True
        assert config.public_key == "pk-test"
        assert config.secret_key == "sk-test"  # noqa: S105

    def test_defaults(self) -> None:
        """Test default values."""
        config = LangfuseConfig()
        assert config.enabled is True
        assert config.public_key is None
        assert config.secret_key is None

    def test_disabled(self) -> None:
        """Test disabled LangFuse."""
        config = LangfuseConfig(enabled=False)
        assert config.enabled is False


class TestSettings:
    """Tests for root Settings model."""

    def test_defaults(self) -> None:
        """Test default settings."""
        settings = Settings()
        assert isinstance(settings.evaluation, EvaluationConfig)
        assert isinstance(settings.thresholds, ThresholdsConfig)
        assert isinstance(settings.mock_akr, MockAKRConfig)
        assert isinstance(settings.database, DatabaseConfig)
        assert isinstance(settings.langfuse, LangfuseConfig)
        assert settings.openai_api_key is None
        assert settings.anthropic_api_key is None

    def test_from_dict(self) -> None:
        """Test creating settings from dictionary."""
        data = {
            "evaluation": {
                "judge_model": "gpt-4",
                "temperature": 0.3,
            },
            "thresholds": {
                "min_accuracy": 0.8,
            },
        }
        settings = Settings(**data)
        assert settings.evaluation.judge_model == "gpt-4"
        assert settings.evaluation.temperature == 0.3
        assert settings.thresholds.min_accuracy == 0.8
        # Other values should be defaults
        assert settings.evaluation.concurrency == 5
        assert settings.thresholds.min_completeness == 0.6

    def test_from_yaml(self, tmp_path: Path) -> None:
        """Test loading from YAML file."""
        yaml_content = """
evaluation:
  judge_model: "claude-3-sonnet"
  temperature: 0.5
  concurrency: 5

thresholds:
  min_accuracy: 0.8
  max_latency_ms: 3000

mock_akr:
  default_mode: "degraded"
  port: 9000
"""
        yaml_file = tmp_path / "config.yaml"
        yaml_file.write_text(yaml_content)

        settings = Settings.from_yaml(yaml_file)
        assert settings.evaluation.judge_model == "claude-3-sonnet"
        assert settings.evaluation.temperature == 0.5
        assert settings.evaluation.concurrency == 5
        assert settings.thresholds.min_accuracy == 0.8
        assert settings.thresholds.max_latency_ms == 3000
        assert settings.mock_akr.default_mode == "degraded"
        assert settings.mock_akr.port == 9000

    def test_from_yaml_missing_file(self, tmp_path: Path) -> None:
        """Test loading from missing YAML file uses defaults."""
        missing_file = tmp_path / "nonexistent.yaml"
        settings = Settings.from_yaml(missing_file)
        # Should use defaults
        assert settings.evaluation.judge_model == "gpt-4o"
        assert settings.evaluation.temperature == 0.0

    def test_from_yaml_empty_file(self, tmp_path: Path) -> None:
        """Test loading from empty YAML file uses defaults."""
        empty_file = tmp_path / "empty.yaml"
        empty_file.write_text("")

        settings = Settings.from_yaml(empty_file)
        # Should use defaults
        assert settings.evaluation.judge_model == "gpt-4o"

    def test_environment_overrides(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test environment variables override YAML values."""
        # Set environment variables
        monkeypatch.setenv("AKR_EVALS_EVALUATION__JUDGE_MODEL", "gpt-4-turbo")
        monkeypatch.setenv("AKR_EVALS_EVALUATION__TEMPERATURE", "0.7")
        monkeypatch.setenv("AKR_EVALS_THRESHOLDS__MIN_ACCURACY", "0.9")

        settings = Settings()
        assert settings.evaluation.judge_model == "gpt-4-turbo"
        assert settings.evaluation.temperature == 0.7
        assert settings.thresholds.min_accuracy == 0.9

    def test_api_keys_from_environment(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test API keys loaded from environment variables."""
        monkeypatch.setenv("AKR_EVALS_OPENAI_API_KEY", "sk-test-openai")
        monkeypatch.setenv("AKR_EVALS_ANTHROPIC_API_KEY", "sk-test-anthropic")

        settings = Settings()
        assert settings.openai_api_key == "sk-test-openai"
        assert settings.anthropic_api_key == "sk-test-anthropic"

    def test_env_vars_without_prefix(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that environment variables support both standard and prefixed names.

        After our fix, unprefixed vars (OPENAI_API_KEY) now work via fallback.
        """
        monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-standard")

        settings = Settings()

        # Should now work with unprefixed var via fallback
        assert settings.openai_api_key == "sk-openai-standard"

    def test_unprefixed_env_vars_fallback(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that unprefixed env vars work as fallback when prefixed not set."""
        # Set only unprefixed vars
        monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-unprefixed")
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-anthropic-unprefixed")
        monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-unprefixed")
        monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-unprefixed")

        settings = Settings()

        # Should fallback to unprefixed vars
        assert settings.openai_api_key == "sk-openai-unprefixed"
        assert settings.anthropic_api_key == "sk-anthropic-unprefixed"
        assert settings.langfuse_public_key == "pk-lf-unprefixed"
        assert settings.langfuse_secret_key == "sk-lf-unprefixed"

    def test_prefixed_takes_precedence_over_unprefixed(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Test that prefixed env vars take precedence when both are set."""
        # Set both prefixed and unprefixed
        monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-unprefixed")
        monkeypatch.setenv("AKR_EVALS_OPENAI_API_KEY", "sk-openai-prefixed")

        monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-unprefixed")
        monkeypatch.setenv("AKR_EVALS_LANGFUSE_PUBLIC_KEY", "pk-lf-prefixed")

        settings = Settings()

        # Prefixed should take precedence
        assert settings.openai_api_key == "sk-openai-prefixed"
        assert settings.langfuse_public_key == "pk-lf-prefixed"


class TestLoadConfig:
    """Tests for load_config function."""

    def test_load_default_config(self) -> None:
        """Test loading default config file."""
        # This assumes config/default.yaml exists in the project
        settings = load_config()
        assert isinstance(settings, Settings)
        assert isinstance(settings.evaluation, EvaluationConfig)

    def test_load_custom_config(self, tmp_path: Path) -> None:
        """Test loading custom config file."""
        yaml_content = """
evaluation:
  judge_model: "custom-model"
  concurrency: 50
"""
        config_file = tmp_path / "custom.yaml"
        config_file.write_text(yaml_content)

        settings = load_config(config_file)
        assert settings.evaluation.judge_model == "custom-model"
        assert settings.evaluation.concurrency == 50

    def test_load_missing_config_uses_defaults(self, tmp_path: Path) -> None:
        """Test loading missing config file uses defaults."""
        missing_file = tmp_path / "missing.yaml"
        settings = load_config(missing_file)
        assert settings.evaluation.judge_model == "gpt-4o"

    def test_load_with_env_overrides(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test environment variables override config file."""
        yaml_content = """
evaluation:
  judge_model: "yaml-model"
  temperature: 0.1
"""
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml_content)

        # Environment variable should override YAML
        monkeypatch.setenv("AKR_EVALS_EVALUATION__JUDGE_MODEL", "env-model")

        settings = load_config(config_file)
        assert settings.evaluation.judge_model == "env-model"
        assert settings.evaluation.temperature == 0.1  # From YAML


class TestConfigValidation:
    """Tests for config validation edge cases."""

    def test_partial_nested_config(self) -> None:
        """Test partial nested configuration."""
        data = {
            "evaluation": {
                "judge_model": "custom-model",
                # Other fields should use defaults
            }
        }
        settings = Settings(**data)
        assert settings.evaluation.judge_model == "custom-model"
        assert settings.evaluation.temperature == 0.0  # Default
        assert settings.evaluation.concurrency == 5  # Default

    def test_extra_fields_ignored(self) -> None:
        """Test that extra fields in config are ignored."""
        data = {
            "evaluation": {"judge_model": "test"},
            "unknown_field": "should be ignored",
            "another_unknown": 123,
        }
        # Should not raise error due to extra="ignore"
        settings = Settings(**data)
        assert settings.evaluation.judge_model == "test"

    def test_invalid_nested_value(self) -> None:
        """Test validation error in nested config."""
        data = {
            "evaluation": {
                "temperature": 5.0,  # Invalid: > 2.0
            }
        }
        with pytest.raises(ValidationError):
            Settings(**data)

    def test_case_insensitive_env_vars(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that environment variables are case-insensitive."""
        # Settings has case_sensitive=False
        monkeypatch.setenv("akr_evals_evaluation__judge_model", "lowercase-env")

        settings = Settings()
        assert settings.evaluation.judge_model == "lowercase-env"


class TestSecurityTests:
    """Security-focused tests for configuration system."""

    def test_api_keys_not_from_yaml(self, tmp_path: Path) -> None:
        """SECURITY: Test that API keys in YAML are ignored (critical security test)."""
        yaml_content = """
evaluation:
  judge_model: "gpt-4o"

openai_api_key: "sk-yaml-key-should-be-ignored"
anthropic_api_key: "sk-anthropic-yaml-ignored"
"""
        yaml_file = tmp_path / "with_keys.yaml"
        yaml_file.write_text(yaml_content)

        settings = Settings.from_yaml(yaml_file)

        # CRITICAL: Keys from YAML must be ignored - only from env
        assert settings.openai_api_key is None
        assert settings.anthropic_api_key is None
        # Other config should load normally
        assert settings.evaluation.judge_model == "gpt-4o"

    def test_api_keys_only_from_env(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """SECURITY: Test API keys only load from environment, not YAML."""
        yaml_content = """
openai_api_key: "sk-yaml-ignored"
"""
        yaml_file = tmp_path / "config.yaml"
        yaml_file.write_text(yaml_content)

        # Set in environment
        monkeypatch.setenv("AKR_EVALS_OPENAI_API_KEY", "sk-env-valid")

        settings = Settings.from_yaml(yaml_file)

        # Must use env value, not YAML value
        assert settings.openai_api_key == "sk-env-valid"

    def test_database_path_traversal_accepted(self) -> None:
        """Test that path traversal attempts are accepted (validation at usage time)."""
        # Path traversal is accepted by config (validation happens at DB open time)
        config = DatabaseConfig(path="../../../etc/passwd")
        assert config.path == "../../../etc/passwd"

    def test_database_absolute_path(self) -> None:
        """Test absolute paths in database config."""
        config = DatabaseConfig(path="/tmp/test.db")  # noqa: S108
        assert config.path == "/tmp/test.db"  # noqa: S108

    def test_yaml_syntax_error_handling(self, tmp_path: Path) -> None:
        """Test YAML with syntax errors raises appropriate error."""
        yaml_content = """
evaluation:
  judge_model: "test"
  invalid: [unclosed
"""
        yaml_file = tmp_path / "invalid.yaml"
        yaml_file.write_text(yaml_content)

        # Should raise YAML parsing error
        with pytest.raises(Exception):  # noqa: B017 - testing any YAML error
            Settings.from_yaml(yaml_file)

    def test_very_long_database_path(self) -> None:
        """Test very long path doesn't cause validation issues."""
        long_path = "a" * 10000
        config = DatabaseConfig(path=long_path)
        assert len(config.path) == 10000

    def test_database_path_with_special_chars(self) -> None:
        """Test database path with special characters."""
        special_path = "data/test-db_v1.0@prod#backup.duckdb"
        config = DatabaseConfig(path=special_path)
        assert config.path == special_path

    def test_env_var_with_three_levels_ignored(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test 3+ level env vars are safely ignored."""
        # Set a 3-level env var
        monkeypatch.setenv("AKR_EVALS_A__B__C", "should-be-ignored")

        # Should not crash, just ignore the variable
        settings = Settings()
        # No easy way to verify it was ignored without logging
        # But at least it shouldn't crash
        assert isinstance(settings, Settings)

    def test_empty_env_var_value(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test empty environment variable values."""
        monkeypatch.setenv("AKR_EVALS_EVALUATION__JUDGE_MODEL", "")

        settings = Settings()
        # Empty string should be accepted
        assert settings.evaluation.judge_model == ""


class TestEdgeCases:
    """Edge case tests for configuration system."""

    def test_type_conversion_float_string(self) -> None:
        """Test that '1.0' is converted correctly."""
        result = Settings._convert_value("1.0")
        # Currently converts to float via float() parsing
        assert isinstance(result, float)
        assert result == 1.0

    def test_type_conversion_integer_string(self) -> None:
        """Test that '42' converts to int."""
        result = Settings._convert_value("42")
        assert isinstance(result, int)
        assert result == 42

    def test_type_conversion_boolean_strings(self) -> None:
        """Test boolean string conversion."""
        assert Settings._convert_value("true") is True
        assert Settings._convert_value("True") is True
        assert Settings._convert_value("TRUE") is True
        assert Settings._convert_value("false") is False
        assert Settings._convert_value("False") is False

    def test_type_conversion_scientific_notation(self) -> None:
        """Test scientific notation conversion."""
        result = Settings._convert_value("1e5")
        assert result == 100000.0
        assert isinstance(result, float)

    def test_type_conversion_special_strings(self) -> None:
        """Test special float strings convert to float."""
        # Python's float() converts these to special float values
        import math

        result_nan = Settings._convert_value("nan")
        assert isinstance(result_nan, float)
        assert math.isnan(result_nan)

        result_inf = Settings._convert_value("inf")
        assert isinstance(result_inf, float)
        assert math.isinf(result_inf) and result_inf > 0

        result_neg_inf = Settings._convert_value("-inf")
        assert isinstance(result_neg_inf, float)
        assert math.isinf(result_neg_inf) and result_neg_inf < 0

    def test_type_conversion_negative_numbers(self) -> None:
        """Test negative number conversion."""
        assert Settings._convert_value("-42") == -42
        assert Settings._convert_value("-3.14") == -3.14

    def test_very_large_yaml_file(self, tmp_path: Path) -> None:
        """Test very large YAML doesn't cause issues."""
        # Create YAML with many comment lines
        yaml_content = "evaluation:\n"
        yaml_content += '  judge_model: "gpt-4o"\n'
        yaml_content += "\n".join([f"# comment {i}" for i in range(1000)])

        yaml_file = tmp_path / "large.yaml"
        yaml_file.write_text(yaml_content)

        # Should load successfully
        settings = Settings.from_yaml(yaml_file)
        assert settings.evaluation.judge_model == "gpt-4o"

    def test_yaml_with_unicode(self, tmp_path: Path) -> None:
        """Test YAML with unicode characters."""
        yaml_content = """
evaluation:
  judge_model: "gpt-4o-🤖"

thresholds:
  min_accuracy: 0.8
"""
        yaml_file = tmp_path / "unicode.yaml"
        yaml_file.write_text(yaml_content, encoding="utf-8")

        settings = Settings.from_yaml(yaml_file)
        assert "🤖" in settings.evaluation.judge_model
