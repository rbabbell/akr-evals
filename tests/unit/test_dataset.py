"""Tests for DatasetManager."""

import json
from datetime import datetime
from pathlib import Path

import pytest

from akr_evals.core.dataset import (
    DatasetManager,
    DatasetNotFoundError,
    DatasetValidationError,
)
from akr_evals.core.schemas import Category


@pytest.fixture
def fixture_data_dir(tmp_path: Path) -> Path:
    """Create fixture data directory."""
    return Path("tests/fixtures/test_cases")


@pytest.fixture
def dataset_manager(fixture_data_dir: Path) -> DatasetManager:
    """Create DatasetManager with fixture data directory."""
    return DatasetManager(data_dir=fixture_data_dir)


@pytest.fixture
def temp_dataset_manager(tmp_path: Path) -> DatasetManager:
    """Create DatasetManager with temporary directory for testing."""
    return DatasetManager(data_dir=tmp_path)


class TestDatasetManager:
    """Tests for DatasetManager initialization."""

    def test_init_with_default_path(self) -> None:
        """Test initialization with default path."""
        manager = DatasetManager()
        assert manager.data_dir == Path("data/test_cases")

    def test_init_with_custom_path(self, tmp_path: Path) -> None:
        """Test initialization with custom path."""
        manager = DatasetManager(data_dir=tmp_path)
        assert manager.data_dir == tmp_path

    def test_init_with_string_path(self) -> None:
        """Test initialization with string path."""
        manager = DatasetManager(data_dir="custom/path")
        assert manager.data_dir == Path("custom/path")


class TestLoad:
    """Tests for loading datasets."""

    def test_load_valid_dataset(self, dataset_manager: DatasetManager) -> None:
        """Test loading a valid dataset."""
        dataset = dataset_manager.load("v1")

        assert dataset.version == "v1"
        assert dataset.description == "Test fixture dataset for unit testing"
        assert dataset.generator_model == "test-model"
        assert len(dataset) == 6  # 3 onboarding + 3 debugging
        assert dataset.created_at == datetime(2025, 12, 3, 0, 0, 0)

    def test_load_dataset_not_found(self, dataset_manager: DatasetManager) -> None:
        """Test loading non-existent dataset."""
        with pytest.raises(DatasetNotFoundError) as exc_info:
            dataset_manager.load("v999")

        assert "v999" in str(exc_info.value)
        assert "not found" in str(exc_info.value).lower()

    def test_load_missing_metadata(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test loading dataset without metadata.json."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()

        with pytest.raises(DatasetNotFoundError) as exc_info:
            temp_dataset_manager.load("v1")

        assert "metadata.json" in str(exc_info.value)

    def test_load_invalid_metadata_json(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test loading dataset with invalid metadata JSON."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()

        metadata_path = version_dir / "metadata.json"
        metadata_path.write_text("invalid json{")

        with pytest.raises(DatasetValidationError):
            temp_dataset_manager.load("v1")

    def test_load_with_invalid_test_case(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test loading dataset with invalid test case."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()

        # Create valid metadata
        metadata = {
            "version": "v1",
            "created_at": "2025-12-03T00:00:00",
            "description": "Test",
            "generator_model": "test",
        }
        (version_dir / "metadata.json").write_text(json.dumps(metadata))

        # Create invalid test case (missing required field)
        invalid_cases = [
            {
                "id": "onb_001",
                "category": "onboarding",
                # Missing 'query' field
                "expected_route": "doc",
                "expected_entities": [],
                "reference_answer": "test answer",
                "difficulty": "easy",
            }
        ]
        (version_dir / "onboarding.json").write_text(json.dumps(invalid_cases))

        with pytest.raises(DatasetValidationError) as exc_info:
            temp_dataset_manager.load("v1")

        assert "validation" in str(exc_info.value).lower()

    def test_load_by_category(self, dataset_manager: DatasetManager) -> None:
        """Test that loaded dataset categorizes test cases correctly."""
        dataset = dataset_manager.load("v1")
        by_category = dataset.by_category

        assert Category.ONBOARDING in by_category
        assert Category.DEBUGGING in by_category
        assert len(by_category[Category.ONBOARDING]) == 3
        assert len(by_category[Category.DEBUGGING]) == 3

    def test_load_with_missing_category_file(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test loading dataset with some missing category files (should succeed)."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()

        # Create valid metadata
        metadata = {
            "version": "v1",
            "created_at": "2025-12-03T00:00:00",
            "description": "Test",
            "generator_model": "test",
        }
        (version_dir / "metadata.json").write_text(json.dumps(metadata))

        # Create only one category file
        valid_cases = [
            {
                "id": "onb_001",
                "category": "onboarding",
                "query": "test query?",
                "expected_route": "doc",
                "expected_entities": [],
                "reference_answer": "test answer with enough characters to pass validation",
                "difficulty": "easy",
            }
        ]
        (version_dir / "onboarding.json").write_text(json.dumps(valid_cases))

        # Should succeed with just one category
        dataset = temp_dataset_manager.load("v1")
        assert len(dataset) == 1


class TestListVersions:
    """Tests for listing dataset versions."""

    def test_list_versions(self, dataset_manager: DatasetManager) -> None:
        """Test listing available versions."""
        versions = dataset_manager.list_versions()
        assert "v1" in versions
        assert isinstance(versions, list)

    def test_list_versions_empty(self, temp_dataset_manager: DatasetManager) -> None:
        """Test listing versions when directory doesn't exist."""
        versions = temp_dataset_manager.list_versions()
        assert versions == []

    def test_list_versions_sorted(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test that versions are returned sorted."""
        (tmp_path / "v3").mkdir()
        (tmp_path / "v1").mkdir()
        (tmp_path / "v2").mkdir()

        versions = temp_dataset_manager.list_versions()
        assert versions == ["v1", "v2", "v3"]

    def test_list_versions_ignores_hidden(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test that hidden directories are ignored."""
        (tmp_path / "v1").mkdir()
        (tmp_path / ".hidden").mkdir()

        versions = temp_dataset_manager.list_versions()
        assert versions == ["v1"]


class TestExists:
    """Tests for checking dataset existence."""

    def test_exists_true(self, dataset_manager: DatasetManager) -> None:
        """Test exists returns True for existing dataset."""
        assert dataset_manager.exists("v1") is True

    def test_exists_false(self, dataset_manager: DatasetManager) -> None:
        """Test exists returns False for non-existent dataset."""
        assert dataset_manager.exists("v999") is False

    def test_exists_file_not_dir(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test exists returns False for file (not directory)."""
        (tmp_path / "v1").touch()  # Create file, not directory
        assert temp_dataset_manager.exists("v1") is False


class TestValidate:
    """Tests for dataset validation."""

    def test_validate_valid_dataset(self, dataset_manager: DatasetManager) -> None:
        """Test validating a valid dataset."""
        errors = dataset_manager.validate("v1")
        assert errors == []

    def test_validate_nonexistent_dataset(
        self, dataset_manager: DatasetManager
    ) -> None:
        """Test validating non-existent dataset."""
        errors = dataset_manager.validate("v999")
        assert len(errors) == 1
        assert "does not exist" in errors[0]

    def test_validate_missing_metadata(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test validating dataset without metadata.json."""
        (tmp_path / "v1").mkdir()

        errors = temp_dataset_manager.validate("v1")
        assert "metadata.json not found" in errors

    def test_validate_invalid_metadata_json(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test validating dataset with invalid metadata JSON."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()
        (version_dir / "metadata.json").write_text("invalid json{")

        errors = temp_dataset_manager.validate("v1")
        assert any("JSON decode error" in error for error in errors)

    def test_validate_missing_metadata_fields(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test validating dataset with incomplete metadata."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()

        # Missing required fields
        metadata = {"version": "v1"}
        (version_dir / "metadata.json").write_text(json.dumps(metadata))

        errors = temp_dataset_manager.validate("v1")
        assert any("Missing required field" in error for error in errors)

    def test_validate_invalid_created_at(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test validating dataset with invalid created_at format."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()

        metadata = {
            "version": "v1",
            "created_at": "invalid-date",
            "description": "Test",
            "generator_model": "test",
        }
        (version_dir / "metadata.json").write_text(json.dumps(metadata))

        errors = temp_dataset_manager.validate("v1")
        assert any("Invalid created_at format" in error for error in errors)

    def test_validate_invalid_test_case(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test validating dataset with invalid test case."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()

        # Create valid metadata
        metadata = {
            "version": "v1",
            "created_at": "2025-12-03T00:00:00",
            "description": "Test",
            "generator_model": "test",
        }
        (version_dir / "metadata.json").write_text(json.dumps(metadata))

        # Create invalid test case
        invalid_cases = [{"id": "onb_001", "category": "onboarding"}]  # Missing fields
        (version_dir / "onboarding.json").write_text(json.dumps(invalid_cases))

        errors = temp_dataset_manager.validate("v1")
        assert len(errors) > 0
        assert any("Validation failed" in error for error in errors)

    def test_validate_no_test_cases(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test validating dataset with no test cases."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()

        # Create valid metadata but no category files
        metadata = {
            "version": "v1",
            "created_at": "2025-12-03T00:00:00",
            "description": "Test",
            "generator_model": "test",
        }
        (version_dir / "metadata.json").write_text(json.dumps(metadata))

        errors = temp_dataset_manager.validate("v1")
        assert "No test cases found" in errors[0]


class TestGetInfo:
    """Tests for getting dataset information."""

    def test_get_info(self, dataset_manager: DatasetManager) -> None:
        """Test getting dataset information."""
        info = dataset_manager.get_info("v1")

        assert info["version"] == "v1"
        assert info["description"] == "Test fixture dataset for unit testing"
        assert info["generator_model"] == "test-model"
        assert info["total_count"] == 6
        assert "by_category" in info
        assert "by_difficulty" in info

    def test_get_info_category_breakdown(
        self, dataset_manager: DatasetManager
    ) -> None:
        """Test that get_info returns category breakdown."""
        info = dataset_manager.get_info("v1")

        assert info["by_category"]["onboarding"] == 3
        assert info["by_category"]["debugging"] == 3

    def test_get_info_difficulty_breakdown(
        self, dataset_manager: DatasetManager
    ) -> None:
        """Test that get_info returns difficulty breakdown."""
        info = dataset_manager.get_info("v1")

        assert "easy" in info["by_difficulty"]
        assert "medium" in info["by_difficulty"]
        assert "hard" in info["by_difficulty"]
        # Total should match test case count
        total_difficulty = sum(info["by_difficulty"].values())
        assert total_difficulty == 6

    def test_get_info_nonexistent_dataset(
        self, dataset_manager: DatasetManager
    ) -> None:
        """Test getting info for non-existent dataset."""
        with pytest.raises(DatasetNotFoundError):
            dataset_manager.get_info("v999")


class TestEdgeCases:
    """Tests for edge cases and error handling."""

    def test_category_file_not_list(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test handling category file that is not a list."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()

        metadata = {
            "version": "v1",
            "created_at": "2025-12-03T00:00:00",
            "description": "Test",
            "generator_model": "test",
        }
        (version_dir / "metadata.json").write_text(json.dumps(metadata))

        # Write dict instead of list
        (version_dir / "onboarding.json").write_text(json.dumps({"invalid": "structure"}))

        with pytest.raises(DatasetValidationError) as exc_info:
            temp_dataset_manager.load("v1")

        assert "Expected list" in str(exc_info.value)

    def test_category_file_invalid_json(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test handling category file with invalid JSON."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()

        metadata = {
            "version": "v1",
            "created_at": "2025-12-03T00:00:00",
            "description": "Test",
            "generator_model": "test",
        }
        (version_dir / "metadata.json").write_text(json.dumps(metadata))

        (version_dir / "onboarding.json").write_text("invalid json{")

        with pytest.raises(DatasetValidationError) as exc_info:
            temp_dataset_manager.load("v1")

        assert "JSON decode error" in str(exc_info.value)


class TestSecurityTests:
    """Security-focused tests for DatasetManager."""

    def test_load_path_traversal_attack(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test that path traversal attacks are prevented."""
        # Create valid dataset in data_dir
        (tmp_path / "v1").mkdir()
        metadata = {
            "version": "v1",
            "created_at": "2025-12-03T00:00:00",
            "description": "Test",
            "generator_model": "test",
        }
        (tmp_path / "v1" / "metadata.json").write_text(json.dumps(metadata))

        # Attempt path traversal - should fail to find dataset
        with pytest.raises(DatasetNotFoundError):
            temp_dataset_manager.load("../etc")

        with pytest.raises(DatasetNotFoundError):
            temp_dataset_manager.load("v1/../../etc")

        with pytest.raises(DatasetNotFoundError):
            temp_dataset_manager.load("..%2F..%2Fetc")  # URL encoded

    def test_exists_path_traversal(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test that exists() prevents path traversal."""
        # Create dataset
        (tmp_path / "v1").mkdir()

        # Path traversal attempts should return False
        assert temp_dataset_manager.exists("../etc") is False
        assert temp_dataset_manager.exists("v1/../../etc") is False

    def test_validate_path_traversal(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test that validate() handles path traversal."""
        errors = temp_dataset_manager.validate("../etc")
        assert len(errors) == 1
        assert "does not exist" in errors[0]

    def test_list_versions_ignores_files(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test that list_versions ignores regular files."""
        (tmp_path / "v1").mkdir()
        (tmp_path / "README.md").touch()  # File, not directory
        (tmp_path / "data.json").touch()  # Another file
        (tmp_path / "v2").mkdir()

        versions = temp_dataset_manager.list_versions()
        assert versions == ["v1", "v2"]
        assert "README.md" not in versions
        assert "data.json" not in versions


class TestAdditionalEdgeCases:
    """Additional edge case tests identified by QA review."""

    def test_load_empty_category_file(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test loading dataset with empty category file."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()

        # Valid metadata
        metadata = {
            "version": "v1",
            "created_at": "2025-12-03T00:00:00",
            "description": "Test with empty category",
            "generator_model": "test",
        }
        (version_dir / "metadata.json").write_text(json.dumps(metadata))

        # Empty category file
        (version_dir / "onboarding.json").write_text("[]")

        # Should load successfully with 0 test cases
        dataset = temp_dataset_manager.load("v1")
        assert len(dataset) == 0
        assert dataset.version == "v1"

    def test_load_with_extra_metadata_fields(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test loading dataset with extra metadata fields (robustness)."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()

        # Metadata with extra fields
        metadata = {
            "version": "v1",
            "created_at": "2025-12-03T00:00:00",
            "description": "Test",
            "generator_model": "test",
            "extra_field": "should be ignored",
            "another_field": 123,
        }
        (version_dir / "metadata.json").write_text(json.dumps(metadata))

        # Should load successfully, ignoring extra fields
        dataset = temp_dataset_manager.load("v1")
        assert dataset.version == "v1"

    def test_load_unicode_in_test_cases(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test loading dataset with Unicode characters."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()

        metadata = {
            "version": "v1",
            "created_at": "2025-12-03T00:00:00",
            "description": "测试数据集 🤖",  # Chinese + emoji
            "generator_model": "test",
        }
        (version_dir / "metadata.json").write_text(
            json.dumps(metadata, ensure_ascii=False), encoding="utf-8"
        )

        unicode_cases = [
            {
                "id": "onb_001",
                "category": "onboarding",
                "query": "How do I use Unicode? 你好世界 🌍",
                "expected_route": "doc",
                "expected_entities": ["unicode", "国际化"],
                "reference_answer": "Unicode support is important for international users. " * 5,
                "difficulty": "easy",
                "metadata": {},
            }
        ]
        (version_dir / "onboarding.json").write_text(
            json.dumps(unicode_cases, ensure_ascii=False), encoding="utf-8"
        )

        dataset = temp_dataset_manager.load("v1")
        assert len(dataset) == 1
        assert "你好世界" in dataset.test_cases[0].query
        assert "🌍" in dataset.test_cases[0].query
        assert dataset.description == "测试数据集 🤖"

    def test_validate_with_extra_files_ignored(
        self, temp_dataset_manager: DatasetManager, tmp_path: Path
    ) -> None:
        """Test that validate ignores extra non-category files."""
        version_dir = tmp_path / "v1"
        version_dir.mkdir()

        metadata = {
            "version": "v1",
            "created_at": "2025-12-03T00:00:00",
            "description": "Test",
            "generator_model": "test",
        }
        (version_dir / "metadata.json").write_text(json.dumps(metadata))

        # Add extra files that should be ignored
        (version_dir / "README.md").touch()
        (version_dir / "notes.txt").touch()

        # Create valid category file
        valid_cases = [
            {
                "id": "onb_001",
                "category": "onboarding",
                "query": "test query with sufficient length to pass validation",
                "expected_route": "doc",
                "expected_entities": [],
                "reference_answer": (
                    "test answer with sufficient length to pass validation"
                ),
                "difficulty": "easy",
                "metadata": {},
            }
        ]
        (version_dir / "onboarding.json").write_text(json.dumps(valid_cases))

        # Should validate successfully, ignoring extra files
        errors = temp_dataset_manager.validate("v1")
        assert errors == []
