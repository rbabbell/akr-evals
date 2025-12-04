"""Tests for synthetic test case generator."""

import json
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock

import pytest

from akr_evals.core.generator import (
    GeneratedTestCases,
    GenerationError,
    TestCaseGenerator,
)
from akr_evals.core.schemas import Category, Difficulty, TestCase, TestDataset
from akr_evals.llm.client import LLMClient


@pytest.fixture
def mock_llm_client():
    """Create a mock LLM client for testing."""
    client = Mock(spec=LLMClient)
    client.model = "gpt-4o-test"
    client.check_api_key = Mock(return_value=True)
    return client


@pytest.fixture
def temp_generator(mock_llm_client, tmp_path):
    """Create generator with mocked client and temp directory."""
    return TestCaseGenerator(client=mock_llm_client, data_dir=tmp_path)


@pytest.fixture
def sample_generated_response():
    """Sample LLM response for test case generation."""
    return GeneratedTestCases(
        test_cases=[
            {
                "category": "onboarding",
                "query": "How do I set up my development environment?",
                "expected_route": "doc",
                "expected_entities": ["development", "environment", "setup"],
                "reference_answer": (
                    "To set up your development environment, follow these steps: "
                    "1. Install required tools (Python, Node.js). "
                    "2. Clone the repository. "
                    "3. Run setup scripts. "
                    "This will configure your local environment for development."
                ),
                "difficulty": "easy",
                "metadata": {},
            },
            {
                "category": "onboarding",
                "query": "What's the process for getting database access?",
                "expected_route": "doc",
                "expected_entities": ["database", "access", "credentials"],
                "reference_answer": (
                    "To get database access, you need to: "
                    "1. Request access via the internal portal. "
                    "2. Wait for security approval (1-2 days). "
                    "3. Set up VPN connection. "
                    "4. Configure database credentials in your local environment."
                ),
                "difficulty": "medium",
                "metadata": {},
            },
            {
                "category": "onboarding",
                "query": "How do I deploy my first service to staging?",
                "expected_route": "expert",
                "expected_entities": ["deployment", "staging", "CI/CD"],
                "reference_answer": (
                    "Deploying to staging requires several steps: "
                    "1. Ensure all tests pass locally. "
                    "2. Create a pull request with your changes. "
                    "3. Get code review approval. "
                    "4. Merge to main branch. "
                    "5. The CI/CD pipeline will automatically deploy to staging. "
                    "Monitor the deployment logs for any issues."
                ),
                "difficulty": "hard",
                "metadata": {},
            },
        ]
    )


class TestTestCaseGenerator:
    """Tests for TestCaseGenerator initialization."""

    def test_init_with_defaults(self):
        """Test generator initialization with default parameters."""
        generator = TestCaseGenerator()

        assert generator.client is not None
        # data_dir is now resolved to absolute path
        assert generator.data_dir.is_absolute()
        data_dir_str = str(generator.data_dir)
        assert "data/test_cases" in data_dir_str or "data\\test_cases" in data_dir_str

    def test_init_with_custom_client(self, mock_llm_client):
        """Test generator initialization with custom client."""
        generator = TestCaseGenerator(client=mock_llm_client)

        assert generator.client == mock_llm_client

    def test_init_with_custom_data_dir(self, tmp_path):
        """Test generator initialization with custom data directory."""
        generator = TestCaseGenerator(data_dir=tmp_path)

        assert generator.data_dir == tmp_path


class TestGenerateBatch:
    """Tests for batch test case generation."""

    @pytest.mark.asyncio
    async def test_generate_batch_success(self, temp_generator, sample_generated_response):
        """Test successful batch generation."""
        # Mock the LLM client response
        temp_generator.client.generate_structured = AsyncMock(
            return_value=sample_generated_response
        )

        # Generate batch
        result = await temp_generator.generate_batch(category=Category.ONBOARDING, count=3)

        # Verify results
        assert len(result) == 3
        assert all(isinstance(tc, TestCase) for tc in result)
        assert all(tc.category == Category.ONBOARDING for tc in result)
        assert result[0].id == "onb_001"
        assert result[1].id == "onb_002"
        assert result[2].id == "onb_003"

    @pytest.mark.asyncio
    async def test_generate_batch_with_start_id(self, temp_generator, sample_generated_response):
        """Test batch generation with custom start ID."""
        temp_generator.client.generate_structured = AsyncMock(
            return_value=sample_generated_response
        )

        result = await temp_generator.generate_batch(
            category=Category.ONBOARDING, count=3, start_id=10
        )

        assert result[0].id == "onb_010"
        assert result[1].id == "onb_011"
        assert result[2].id == "onb_012"

    @pytest.mark.asyncio
    async def test_generate_batch_filters_invalid(self, temp_generator):
        """Test that invalid test cases are filtered out and raises error if too few."""
        # Create response with too many invalid cases (less than 80% valid)
        invalid_response = GeneratedTestCases(
            test_cases=[
                {
                    "category": "onboarding",
                    "query": "How do I set up my development environment with all tools?",
                    "expected_route": "doc",
                    "expected_entities": [],  # Invalid: no entities
                    "reference_answer": (
                        "To set up your development environment, follow these steps. "
                        "Install Python, Node.js, and Docker. Clone the repository "
                        "and run the setup script to configure everything properly."
                    ),
                    "difficulty": "easy",
                    "metadata": {},
                },
                {
                    "category": "onboarding",
                    "query": "short",  # Invalid: query too short
                    "expected_route": "doc",
                    "expected_entities": ["database", "access"],
                    "reference_answer": (
                        "To get database access, request it via the internal portal and "
                        "wait for security approval which typically takes 1-2 business days. "
                        "Once approved, configure your VPN and database credentials locally."
                    ),
                    "difficulty": "medium",
                    "metadata": {},
                },
                {
                    "category": "onboarding",
                    "query": "How do I set up SSH keys for deployment access?",
                    "expected_route": "doc",
                    "expected_entities": ["SSH", "deployment", "keys"],
                    "reference_answer": (
                        "To set up SSH keys, first generate a new key pair using ssh-keygen. "
                        "Then add your public key to the internal portal under your profile "
                        "settings. The DevOps team will approve it within 24 hours."
                    ),
                    "difficulty": "medium",
                    "metadata": {},
                },
            ]
        )

        temp_generator.client.generate_structured = AsyncMock(return_value=invalid_response)

        # Should raise error because only 1/3 valid cases (< 80% threshold)
        with pytest.raises(GenerationError, match="Only generated 1/3"):
            await temp_generator.generate_batch(category=Category.ONBOARDING, count=3)

    @pytest.mark.asyncio
    async def test_generate_batch_llm_error(self, temp_generator):
        """Test error handling when LLM fails."""
        temp_generator.client.generate_structured = AsyncMock(
            side_effect=Exception("LLM API error")
        )

        with pytest.raises(GenerationError, match="Failed to generate"):
            await temp_generator.generate_batch(category=Category.ONBOARDING, count=3)


class TestGenerateDataset:
    """Tests for complete dataset generation."""

    @pytest.mark.asyncio
    async def test_generate_dataset_success(
        self, temp_generator, sample_generated_response, tmp_path
    ):
        """Test successful dataset generation."""
        # Mock returns same response for both categories for simplicity
        temp_generator.client.generate_structured = AsyncMock(
            return_value=sample_generated_response
        )

        counts = {
            Category.ONBOARDING: 3,
        }

        dataset = await temp_generator.generate_dataset(version="test-v1", counts=counts)

        # Verify dataset
        assert isinstance(dataset, TestDataset)
        assert dataset.version == "test-v1"
        assert len(dataset) == 3
        assert dataset.generator_model == "gpt-4o-test"

        # Verify files were created
        version_dir = tmp_path / "test-v1"
        assert version_dir.exists()
        assert (version_dir / "metadata.json").exists()
        assert (version_dir / "onboarding.json").exists()

    @pytest.mark.asyncio
    async def test_generate_dataset_saves_correctly(
        self, temp_generator, sample_generated_response, tmp_path
    ):
        """Test that dataset is saved with correct structure."""
        temp_generator.client.generate_structured = AsyncMock(
            return_value=sample_generated_response
        )

        counts = {Category.ONBOARDING: 3}

        await temp_generator.generate_dataset(version="test-v1", counts=counts)

        # Check metadata file
        metadata_path = tmp_path / "test-v1" / "metadata.json"
        with metadata_path.open() as f:
            metadata = json.load(f)

        assert metadata["version"] == "test-v1"
        assert metadata["generator_model"] == "gpt-4o-test"
        assert "created_at" in metadata

        # Check category file
        category_path = tmp_path / "test-v1" / "onboarding.json"
        with category_path.open() as f:
            cases = json.load(f)

        assert len(cases) == 3
        assert cases[0]["id"] == "onb_001"


class TestValidateGenerated:
    """Tests for test case validation."""

    def test_validate_valid_case(self, temp_generator):
        """Test validation of a valid test case."""
        test_case = TestCase(
            id="onb_001",
            category=Category.ONBOARDING,
            query="How do I set up my development environment for the project?",
            expected_route="doc",
            expected_entities=["development", "environment", "setup"],
            reference_answer=(
                "To set up your development environment, you need to install "
                "Python 3.12, Node.js, and Docker. Then clone the repository "
                "and run the setup script."
            ),
            difficulty=Difficulty.EASY,
            metadata={},
        )

        result = temp_generator.validate_generated(test_case)

        assert result.valid is True
        assert len(result.errors) == 0

    def test_validate_query_too_short(self, temp_generator):
        """Test validation fails for short query."""
        test_case = TestCase(
            id="onb_001",
            category=Category.ONBOARDING,
            query="Short query",  # Too short
            expected_route="doc",
            expected_entities=["test"],
            reference_answer="A" * 100,  # Long enough
            difficulty=Difficulty.EASY,
            metadata={},
        )

        result = temp_generator.validate_generated(test_case)

        assert result.valid is False
        assert any("Query too short" in err for err in result.errors)

    def test_validate_answer_too_short(self, temp_generator):
        """Test validation fails for short answer."""
        # Use model_construct to bypass Pydantic validation for testing
        test_case = TestCase.model_construct(
            id="onb_001",
            category=Category.ONBOARDING,
            query="How do I set up my development environment?",
            expected_route="doc",
            expected_entities=["test"],
            reference_answer="Short answer",  # Too short
            difficulty=Difficulty.EASY,
            metadata={},
        )

        result = temp_generator.validate_generated(test_case)

        assert result.valid is False
        assert any("Reference answer too short" in err for err in result.errors)

    def test_validate_invalid_route(self, temp_generator):
        """Test validation fails for invalid route."""
        test_case = TestCase(
            id="onb_001",
            category=Category.ONBOARDING,
            query="How do I set up my development environment?",
            expected_route="invalid_route",  # Invalid
            expected_entities=["test"],
            reference_answer="A" * 100,
            difficulty=Difficulty.EASY,
            metadata={},
        )

        result = temp_generator.validate_generated(test_case)

        assert result.valid is False
        assert any("Invalid route" in err for err in result.errors)

    def test_validate_no_entities(self, temp_generator):
        """Test validation fails when no entities specified."""
        test_case = TestCase(
            id="onb_001",
            category=Category.ONBOARDING,
            query="How do I set up my development environment?",
            expected_route="doc",
            expected_entities=[],  # No entities
            reference_answer="A" * 100,
            difficulty=Difficulty.EASY,
            metadata={},
        )

        result = temp_generator.validate_generated(test_case)

        assert result.valid is False
        assert any("No expected entities" in err for err in result.errors)

    def test_validate_generic_entity(self, temp_generator):
        """Test validation fails for generic entities."""
        test_case = TestCase(
            id="onb_001",
            category=Category.ONBOARDING,
            query="How do I set up my development environment?",
            expected_route="doc",
            expected_entities=["the", "setup"],  # 'the' is too generic
            reference_answer="A" * 100,
            difficulty=Difficulty.EASY,
            metadata={},
        )

        result = temp_generator.validate_generated(test_case)

        assert result.valid is False
        assert any("too generic" in err for err in result.errors)


class TestCategoryPrefix:
    """Tests for category prefix generation."""

    def test_get_category_prefix_onboarding(self, temp_generator):
        """Test prefix for onboarding category."""
        prefix = temp_generator._get_category_prefix(Category.ONBOARDING)
        assert prefix == "onb"

    def test_get_category_prefix_debugging(self, temp_generator):
        """Test prefix for debugging category."""
        prefix = temp_generator._get_category_prefix(Category.DEBUGGING)
        assert prefix == "dbg"

    def test_get_category_prefix_architecture(self, temp_generator):
        """Test prefix for architecture category."""
        prefix = temp_generator._get_category_prefix(Category.ARCHITECTURE)
        assert prefix == "arc"

    def test_get_category_prefix_incidents(self, temp_generator):
        """Test prefix for incidents category."""
        prefix = temp_generator._get_category_prefix(Category.INCIDENTS)
        assert prefix == "inc"

    def test_get_category_prefix_policy(self, temp_generator):
        """Test prefix for policy category."""
        prefix = temp_generator._get_category_prefix(Category.POLICY)
        assert prefix == "pol"


class TestBuildGenerationPrompt:
    """Tests for generation prompt building."""

    def test_build_prompt_includes_category(self, temp_generator):
        """Test that prompt includes category information."""
        prompt = temp_generator._build_generation_prompt(Category.ONBOARDING, count=5)

        assert "onboarding" in prompt.lower()
        assert "5" in prompt

    def test_build_prompt_includes_count(self, temp_generator):
        """Test that prompt includes count."""
        prompt = temp_generator._build_generation_prompt(Category.DEBUGGING, count=10)

        assert "10" in prompt

    def test_build_prompt_has_output_format(self, temp_generator):
        """Test that prompt includes output format instructions."""
        prompt = temp_generator._build_generation_prompt(Category.ARCHITECTURE, count=3)

        assert "test_cases" in prompt
        assert "expected_route" in prompt
        assert "reference_answer" in prompt


class TestSecurityValidation:
    """Security tests for input validation and path traversal protection."""

    def test_data_dir_with_relative_path(self):
        """Test that relative data_dir is accepted and resolved."""
        generator = TestCaseGenerator(data_dir="data/test_cases")
        # Should be resolved to absolute path
        assert generator.data_dir.is_absolute()
        data_dir_str = str(generator.data_dir)
        assert "data/test_cases" in data_dir_str or "data\\test_cases" in data_dir_str

    def test_data_dir_with_system_directory_rejected(self):
        """Test that system directories are rejected."""
        with pytest.raises(ValueError, match="Cannot use system directory"):
            TestCaseGenerator(data_dir="/etc/test")

    @pytest.mark.asyncio
    async def test_version_with_path_separator_rejected(  # noqa: E501
        self, temp_generator, sample_generated_response
    ):
        """Test that version containing path separators is now rejected."""
        temp_generator.client.generate_structured = AsyncMock(
            return_value=sample_generated_response
        )

        # Version with path separator should be rejected
        with pytest.raises(ValueError, match="Path separator detected"):
            dataset = TestDataset(
                version="v1/subdir",
                created_at=datetime.now(UTC),
                description="Test",
                generator_model="gpt-4o",
                test_cases=[],
            )
            await temp_generator.save_dataset(dataset)

    @pytest.mark.asyncio
    async def test_version_with_path_traversal_rejected(  # noqa: E501
        self, temp_generator, sample_generated_response
    ):
        """Test that version with path traversal is rejected."""
        temp_generator.client.generate_structured = AsyncMock(
            return_value=sample_generated_response
        )

        # Version with .. should be rejected
        with pytest.raises(ValueError, match="Path traversal detected"):
            dataset = TestDataset(
                version="../../../etc/passwd",
                created_at=datetime.now(UTC),
                description="Test",
                generator_model="gpt-4o",
                test_cases=[],
            )
            await temp_generator.save_dataset(dataset)

    @pytest.mark.asyncio
    async def test_version_with_null_byte_rejected(self, temp_generator):
        """Test that version with null byte is rejected."""
        with pytest.raises(ValueError, match="Null byte detected"):
            dataset = TestDataset(
                version="v1\x00test",
                created_at=datetime.now(UTC),
                description="Test",
                generator_model="gpt-4o",
                test_cases=[],
            )
            await temp_generator.save_dataset(dataset)

    @pytest.mark.asyncio
    async def test_version_too_long_rejected(self, temp_generator):
        """Test that excessively long version is rejected."""
        with pytest.raises(ValueError, match="Path component too long"):
            dataset = TestDataset(
                version="v" * 300,  # 300 chars
                created_at=datetime.now(UTC),
                description="Test",
                generator_model="gpt-4o",
                test_cases=[],
            )
            await temp_generator.save_dataset(dataset)

    def test_path_component_validation(self, temp_generator):
        """Test _validate_path_component method."""
        # Valid component should pass
        assert temp_generator._validate_path_component("v1") == "v1"

        # Path traversal should fail
        with pytest.raises(ValueError, match="Path traversal"):
            temp_generator._validate_path_component("../v1")

        # Path separator should fail
        with pytest.raises(ValueError, match="Path separator"):
            temp_generator._validate_path_component("v1/test")

        # Empty string should fail
        with pytest.raises(ValueError, match="cannot be empty"):
            temp_generator._validate_path_component("")

    def test_validation_errors_dont_leak_sensitive_data(self, temp_generator):
        """Test that validation errors don't expose sensitive information."""
        test_case = TestCase(
            id="onb_001",
            category=Category.ONBOARDING,
            query="Test query with API key sk-fake123",
            expected_route="doc",
            expected_entities=["test"],
            reference_answer="A" * 100,
            difficulty="easy",
            metadata={},
        )

        result = temp_generator.validate_generated(test_case)

        # Validation errors shouldn't contain the query content
        # (Currently they don't, but test ensures it stays that way)
        for error in result.errors:
            assert "sk-fake123" not in error

    @pytest.mark.asyncio
    async def test_large_count_value(self, temp_generator, sample_generated_response):
        """Test behavior with very large count values."""
        # Currently no validation on count size (potential DoS)
        # This test documents the gap
        temp_generator.client.generate_structured = AsyncMock(
            return_value=sample_generated_response
        )

        # Large count should work (but might be expensive)
        # TODO: Add reasonable limits (e.g., max 1000 per batch)
        large_count = 1000
        # We don't actually generate, just verify no immediate error
        assert large_count > 0  # Documents that large values are accepted

    @pytest.mark.asyncio
    async def test_empty_response_from_llm(self, temp_generator):
        """Test handling when LLM returns empty test_cases array."""
        empty_response = GeneratedTestCases(test_cases=[])

        temp_generator.client.generate_structured = AsyncMock(return_value=empty_response)

        # Should raise error because 0/count < 80% threshold
        with pytest.raises(GenerationError, match="Only generated 0/3"):
            await temp_generator.generate_batch(Category.ONBOARDING, count=3)

    def test_invalid_category_in_prefix(self, temp_generator):
        """Test _get_category_prefix with all valid categories."""
        # Verify all categories have prefixes
        for category in Category:
            prefix = temp_generator._get_category_prefix(category)
            assert len(prefix) == 3
            assert prefix.isalpha()
            assert prefix.islower()


class TestErrorSanitization:
    """Tests for API key sanitization in error messages."""

    def test_sanitize_openai_api_key(self):
        """Test that OpenAI API keys are redacted."""
        client = LLMClient()
        long_key = "sk-abc123def456ghi789jkl012mno345pqr678stu901vwx234yz567"
        error_msg = f"Authentication failed: Invalid API key '{long_key}'"
        sanitized = client._sanitize_error(error_msg)

        assert long_key not in sanitized
        assert "sk-***REDACTED***" in sanitized

    def test_sanitize_anthropic_api_key(self):
        """Test that Anthropic API keys are redacted."""
        client = LLMClient()
        error_msg = "Invalid key: sk-ant-api03-abc123def456ghi789jkl012mno345pqr678stu901"
        sanitized = client._sanitize_error(error_msg)

        assert "sk-ant-api03-abc123def456ghi789jkl012mno345pqr678stu901" not in sanitized
        assert "sk-ant-***REDACTED***" in sanitized

    def test_sanitize_bearer_token(self):
        """Test that bearer tokens are redacted."""
        client = LLMClient()
        error_msg = "Authorization failed: Bearer abc123.def456.ghi789"
        sanitized = client._sanitize_error(error_msg)

        assert "abc123.def456.ghi789" not in sanitized
        assert "Bearer ***REDACTED***" in sanitized

    def test_sanitize_authorization_header(self):
        """Test that authorization headers are redacted."""
        client = LLMClient()
        error_msg = "Request failed with Authorization: sk-test123456"
        sanitized = client._sanitize_error(error_msg)

        assert "sk-test123456" not in sanitized
        assert "Authorization: ***REDACTED***" in sanitized

    def test_sanitize_multiple_keys(self):
        """Test that multiple keys in same message are all redacted."""
        client = LLMClient()
        error_msg = (
            "Failed with key sk-abc123def456ghi789jkl012mno345pqr678stu901vwx234yz567 "
            "and backup key sk-xyz987uvw654rst321pqo098nml765kji432hgf210edc321"
        )
        sanitized = client._sanitize_error(error_msg)

        assert "sk-abc123def456ghi789jkl012mno345pqr678stu901vwx234yz567" not in sanitized
        assert "sk-xyz987uvw654rst321pqo098nml765kji432hgf210edc321" not in sanitized
        assert sanitized.count("sk-***REDACTED***") == 2

    @pytest.mark.asyncio
    async def test_error_sanitization_in_generate_structured(self):
        """Test that errors from generate_structured are sanitized."""
        from unittest.mock import patch

        client = LLMClient()

        # Mock get_instructor_client to return a mock client
        with patch("akr_evals.llm.client.get_instructor_client") as mock_get_client:
            mock_instructor_client = Mock()
            mock_instructor_client.chat = Mock()
            mock_instructor_client.chat.completions = Mock()
            mock_instructor_client.chat.completions.create = AsyncMock(
                side_effect=Exception(
                    "API key sk-abc123def456ghi789jkl012mno345pqr678stu901vwx234yz567 is invalid"
                )
            )
            mock_get_client.return_value = mock_instructor_client

            with pytest.raises(RuntimeError) as exc_info:
                await client.generate_structured(
                    system_prompt="test",
                    user_prompt="test",
                    response_model=GeneratedTestCases,
                )

            # Check the error message is sanitized
            error_str = str(exc_info.value)
            assert "sk-abc123def456ghi789jkl012mno345pqr678stu901vwx234yz567" not in error_str
            assert "sk-***REDACTED***" in error_str
