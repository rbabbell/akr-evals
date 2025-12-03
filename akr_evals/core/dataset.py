"""Dataset management for loading and validating versioned test case datasets."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from akr_evals.core.schemas import Category, TestCase, TestDataset


class DatasetNotFoundError(Exception):
    """Raised when a dataset version doesn't exist."""

    pass


class DatasetValidationError(Exception):
    """Raised when a dataset fails validation."""

    pass


class DatasetManager:
    """Manager for loading and validating versioned test case datasets.

    Datasets are stored in the following structure:
        {data_dir}/
            v1/
                metadata.json
                onboarding.json
                debugging.json
                architecture.json
                incidents.json
                policy.json
            v2/
                ...

    Each category file contains a list of test cases in JSON format.
    """

    def __init__(self, data_dir: Path | str = "data/test_cases") -> None:
        """Initialize the DatasetManager.

        Args:
            data_dir: Root directory containing versioned datasets
        """
        self.data_dir = Path(data_dir)

    def load(self, version: str) -> TestDataset:
        """Load a versioned dataset.

        Args:
            version: Dataset version (e.g., "v1", "v2")

        Returns:
            TestDataset with all test cases loaded and validated

        Raises:
            DatasetNotFoundError: If the dataset version doesn't exist
            DatasetValidationError: If any test cases fail validation
        """
        version_dir = self.data_dir / version

        if not version_dir.exists():
            raise DatasetNotFoundError(
                f"Dataset version '{version}' not found at {version_dir}"
            )

        # Load metadata
        metadata_path = version_dir / "metadata.json"
        if not metadata_path.exists():
            raise DatasetNotFoundError(
                f"metadata.json not found for dataset '{version}' at {metadata_path}"
            )

        try:
            with metadata_path.open("r") as f:
                metadata = json.load(f)
        except json.JSONDecodeError as e:
            raise DatasetValidationError(
                f"metadata.json: Invalid JSON - {str(e)}"
            ) from e

        # Load test cases from each category file
        all_test_cases: list[TestCase] = []
        errors: list[str] = []

        for category in Category:
            category_file = version_dir / f"{category.value}.json"

            if not category_file.exists():
                # Category file is optional - skip if not present
                continue

            try:
                with category_file.open("r") as f:
                    category_data = json.load(f)

                # Validate each test case
                if not isinstance(category_data, list):
                    errors.append(
                        f"{category.value}.json: Expected list, got {type(category_data).__name__}"
                    )
                    continue

                for idx, test_case_data in enumerate(category_data):
                    try:
                        test_case = TestCase(**test_case_data)
                        all_test_cases.append(test_case)
                    except Exception as e:
                        errors.append(
                            f"{category.value}.json[{idx}]: Validation failed - {str(e)}"
                        )

            except json.JSONDecodeError as e:
                errors.append(f"{category.value}.json: JSON decode error - {str(e)}")
            except Exception as e:
                errors.append(f"{category.value}.json: Error loading file - {str(e)}")

        if errors:
            raise DatasetValidationError(
                f"Dataset '{version}' has {len(errors)} validation errors:\n"
                + "\n".join(errors)
            )

        # Create TestDataset
        return TestDataset(
            version=metadata.get("version", version),
            created_at=datetime.fromisoformat(metadata["created_at"]),
            description=metadata.get("description", ""),
            generator_model=metadata.get("generator_model", "unknown"),
            test_cases=all_test_cases,
        )

    def list_versions(self) -> list[str]:
        """List all available dataset versions.

        Returns:
            List of version names sorted alphabetically (e.g., ["v1", "v2"])
        """
        if not self.data_dir.exists():
            return []

        versions = [
            d.name
            for d in self.data_dir.iterdir()
            if d.is_dir() and not d.name.startswith(".")
        ]
        return sorted(versions)

    def exists(self, version: str) -> bool:
        """Check if a dataset version exists.

        Args:
            version: Dataset version to check

        Returns:
            True if the version exists, False otherwise
        """
        version_dir = self.data_dir / version
        return version_dir.exists() and version_dir.is_dir()

    def validate(self, version: str) -> list[str]:
        """Validate a dataset and return list of errors.

        Args:
            version: Dataset version to validate

        Returns:
            List of validation error messages (empty if valid)
        """
        errors: list[str] = []

        # Check version exists
        if not self.exists(version):
            errors.append(f"Dataset version '{version}' does not exist")
            return errors

        version_dir = self.data_dir / version

        # Check metadata.json exists
        metadata_path = version_dir / "metadata.json"
        if not metadata_path.exists():
            errors.append("metadata.json not found")
        else:
            # Validate metadata structure
            try:
                with metadata_path.open("r") as f:
                    metadata = json.load(f)

                required_fields = ["version", "created_at", "description", "generator_model"]
                for field in required_fields:
                    if field not in metadata:
                        errors.append(f"metadata.json: Missing required field '{field}'")

                # Validate created_at format
                if "created_at" in metadata:
                    try:
                        datetime.fromisoformat(metadata["created_at"])
                    except ValueError as e:
                        errors.append(
                            f"metadata.json: Invalid created_at format - {str(e)}"
                        )

            except json.JSONDecodeError as e:
                errors.append(f"metadata.json: JSON decode error - {str(e)}")
            except Exception as e:
                errors.append(f"metadata.json: Error reading file - {str(e)}")

        # Validate each category file
        test_case_count = 0
        for category in Category:
            category_file = version_dir / f"{category.value}.json"

            if not category_file.exists():
                # Category file is optional
                continue

            try:
                with category_file.open("r") as f:
                    category_data = json.load(f)

                if not isinstance(category_data, list):
                    errors.append(
                        f"{category.value}.json: Expected list, got {type(category_data).__name__}"
                    )
                    continue

                # Validate each test case
                for idx, test_case_data in enumerate(category_data):
                    try:
                        TestCase(**test_case_data)
                        test_case_count += 1
                    except Exception as e:
                        errors.append(
                            f"{category.value}.json[{idx}]: Validation failed - {str(e)}"
                        )

            except json.JSONDecodeError as e:
                errors.append(f"{category.value}.json: JSON decode error - {str(e)}")
            except Exception as e:
                errors.append(f"{category.value}.json: Error reading file - {str(e)}")

        # Warn if no test cases found
        if test_case_count == 0 and not errors:
            errors.append("No test cases found in any category file")

        return errors

    def get_info(self, version: str) -> dict[str, Any]:
        """Get information about a dataset version.

        Args:
            version: Dataset version

        Returns:
            Dictionary with dataset information

        Raises:
            DatasetNotFoundError: If the dataset version doesn't exist
        """
        if not self.exists(version):
            raise DatasetNotFoundError(f"Dataset version '{version}' not found")

        dataset = self.load(version)

        # Calculate statistics
        by_category = dataset.by_category
        category_stats = {
            category.value: len(cases) for category, cases in by_category.items()
        }

        # Calculate difficulty distribution
        difficulty_stats = {"easy": 0, "medium": 0, "hard": 0}
        for test_case in dataset.test_cases:
            difficulty_stats[test_case.difficulty.value] += 1

        return {
            "version": dataset.version,
            "created_at": dataset.created_at.isoformat(),
            "description": dataset.description,
            "generator_model": dataset.generator_model,
            "total_count": len(dataset),
            "by_category": category_stats,
            "by_difficulty": difficulty_stats,
        }
