"""Synthetic test case generator using LLM."""

import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import structlog
from pydantic import BaseModel, Field, ValidationError

from akr_evals.core.schemas import Category, TestCase, TestDataset
from akr_evals.llm.client import LLMClient
from akr_evals.llm.prompts import CATEGORY_PROMPTS, GENERATION_SYSTEM_PROMPT

logger = structlog.get_logger()


class GenerationError(Exception):
    """Raised when test case generation fails."""

    pass


class ValidationResult(BaseModel):
    """Result of validating a generated test case."""

    valid: bool
    errors: list[str] = Field(default_factory=list)


class GeneratedTestCases(BaseModel):
    """Pydantic model for batch test case generation from LLM."""

    test_cases: list[dict[str, Any]] = Field(
        ..., description="List of generated test cases"
    )


class TestCaseGenerator:
    """Generate synthetic test cases using LLM.

    Attributes:
        client: LLM client for generation
        data_dir: Directory to save generated datasets
    """

    def __init__(
        self,
        client: LLMClient | None = None,
        data_dir: Path | str = "data/test_cases",
    ) -> None:
        """Initialize the generator.

        Args:
            client: LLM client (creates default if None)
            data_dir: Directory for saving datasets

        Raises:
            ValueError: If data_dir contains path traversal sequences
        """
        self.client = client or LLMClient()
        self.data_dir = self._validate_data_dir(data_dir)

    async def generate_batch(
        self,
        category: Category,
        count: int,
        start_id: int = 1,
    ) -> list[TestCase]:
        """Generate a batch of test cases for a specific category.

        Args:
            category: Category to generate test cases for
            count: Number of test cases to generate
            start_id: Starting ID number for test case IDs

        Returns:
            List of validated TestCase objects

        Raises:
            GenerationError: If generation fails after retries
        """
        # Get category prefix (e.g., 'onb' for onboarding)
        prefix = self._get_category_prefix(category)

        # Build the generation prompt
        user_prompt = self._build_generation_prompt(category, count)

        try:
            # Generate structured output
            response = await self.client.generate_structured(
                system_prompt=GENERATION_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                response_model=GeneratedTestCases,
            )

            # Convert to TestCase objects with unique IDs
            test_cases: list[TestCase] = []
            for i, tc_dict in enumerate(response.test_cases[:count], start=start_id):
                # Add unique ID
                tc_dict["id"] = f"{prefix}_{i:03d}"

                # Validate and create TestCase
                try:
                    test_case = TestCase(**tc_dict)
                    # Run quality validation
                    validation = self.validate_generated(test_case)
                    if validation.valid:
                        test_cases.append(test_case)
                    else:
                        # Log validation errors but don't fail
                        logger.warning(
                            "test_case_validation_failed",
                            test_case_id=tc_dict["id"],
                            error_count=len(validation.errors),
                            category=category.value,
                        )
                except ValidationError as e:
                    logger.warning(
                        "test_case_pydantic_validation_failed",
                        test_case_id=tc_dict.get("id", "unknown"),
                        error=str(e),
                        category=category.value,
                    )
                    continue

            if len(test_cases) < count * 0.8:  # Less than 80% success rate
                raise GenerationError(
                    f"Only generated {len(test_cases)}/{count} valid test cases"
                )

            return test_cases

        except Exception as e:
            raise GenerationError(f"Failed to generate test cases: {e}") from e

    async def generate_dataset(
        self,
        version: str,
        counts: dict[Category, int],
        concurrency: int = 3,
    ) -> TestDataset:
        """Generate a complete dataset with multiple categories.

        Args:
            version: Dataset version identifier (e.g., 'v1')
            counts: Number of test cases per category
            concurrency: Maximum concurrent generation tasks

        Returns:
            Complete TestDataset with all categories

        Raises:
            GenerationError: If generation fails
        """
        # Create semaphore for concurrency control
        semaphore = asyncio.Semaphore(concurrency)

        async def generate_with_semaphore(
            cat: Category, count: int
        ) -> list[TestCase]:
            async with semaphore:
                return await self.generate_batch(cat, count)

        # Generate all categories in parallel
        tasks = [
            generate_with_semaphore(category, count)
            for category, count in counts.items()
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Collect all test cases
        all_test_cases: list[TestCase] = []
        for result in results:
            if isinstance(result, Exception):
                raise GenerationError(f"Category generation failed: {result}")
            all_test_cases.extend(result)

        # Create TestDataset
        dataset = TestDataset(
            version=version,
            created_at=datetime.now(UTC),
            description=f"Synthetic dataset generated with {self.client.model}",
            generator_model=self.client.model,
            test_cases=all_test_cases,
        )

        # Save dataset to disk
        await self.save_dataset(dataset)

        return dataset

    async def save_dataset(self, dataset: TestDataset) -> None:
        """Save dataset to versioned directory.

        Args:
            dataset: TestDataset to save

        Raises:
            IOError: If saving fails
            ValueError: If version contains invalid path components
        """
        # Validate version string to prevent path traversal
        validated_version = self._validate_path_component(dataset.version)
        version_dir = self.data_dir / validated_version

        # Double-check the resolved path is still within data_dir
        if not version_dir.resolve().is_relative_to(self.data_dir.resolve()):
            raise ValueError(
                f"Path traversal detected: '{dataset.version}' escapes data directory"
            )

        version_dir.mkdir(parents=True, exist_ok=True)

        # Save metadata
        metadata = {
            "version": dataset.version,
            "created_at": dataset.created_at.isoformat(),
            "description": dataset.description,
            "generator_model": dataset.generator_model,
        }
        metadata_path = version_dir / "metadata.json"
        metadata_path.write_text(json.dumps(metadata, indent=2))

        # Save test cases by category
        for category, cases in dataset.by_category.items():
            if not cases:  # Skip empty categories
                continue

            category_file = version_dir / f"{category.value}.json"
            cases_data = [case.model_dump(mode="json") for case in cases]
            category_file.write_text(json.dumps(cases_data, indent=2))

    def validate_generated(self, test_case: TestCase) -> ValidationResult:
        """Validate a generated test case for quality.

        Args:
            test_case: Test case to validate

        Returns:
            ValidationResult with valid flag and error messages
        """
        errors: list[str] = []

        # Check query length (should be meaningful)
        if len(test_case.query) < 20:
            errors.append("Query too short (< 20 chars)")

        # Check answer length (should be comprehensive)
        if len(test_case.reference_answer) < 100:
            errors.append("Reference answer too short (< 100 chars)")

        # Check expected_route is valid
        valid_routes = {"doc", "search", "expert", "jira", "code"}
        if test_case.expected_route not in valid_routes:
            errors.append(
                f"Invalid route '{test_case.expected_route}' "
                f"(must be one of {valid_routes})"
            )

        # Check entities are present
        if len(test_case.expected_entities) == 0:
            errors.append("No expected entities specified")

        # Check entities aren't too generic
        generic_entities = {"the", "a", "an", "it", "this", "that"}
        for entity in test_case.expected_entities:
            if entity.lower() in generic_entities:
                errors.append(f"Entity '{entity}' is too generic")
                break

        return ValidationResult(valid=len(errors) == 0, errors=errors)

    def _get_category_prefix(self, category: Category) -> str:
        """Get 3-letter prefix for category IDs.

        Args:
            category: Category enum value

        Returns:
            3-letter prefix (e.g., 'onb' for ONBOARDING)
        """
        prefixes = {
            Category.ONBOARDING: "onb",
            Category.DEBUGGING: "dbg",
            Category.ARCHITECTURE: "arc",
            Category.INCIDENTS: "inc",
            Category.POLICY: "pol",
        }
        return prefixes[category]

    def _build_generation_prompt(self, category: Category, count: int) -> str:
        """Build the generation prompt for a specific category.

        Args:
            category: Category to generate for
            count: Number of test cases to generate

        Returns:
            Formatted prompt string
        """
        category_prompt = CATEGORY_PROMPTS[category]

        return f"""{category_prompt}

**YOUR TASK:**
Generate exactly {count} high-quality test cases for the {category.value} category.

**OUTPUT FORMAT:**
Return a JSON object with a "test_cases" array. Each test case should have:
- category: "{category.value}"
- query: The engineer's question (10-500 chars)
- expected_route: One of [doc, search, expert, jira, code]
- expected_entities: Array of 2-5 relevant technical terms
- reference_answer: Comprehensive answer (50-2000 chars)
- difficulty: One of [easy, medium, hard]
- metadata: Empty object {{}}

**IMPORTANT:**
- Do NOT include the "id" field - it will be assigned automatically
- Ensure diversity in difficulty (mix of easy, medium, hard)
- Ensure diversity in scenarios within the category
- Make queries realistic and natural
- Make reference answers helpful and detailed
- Include relevant technical terms as entities

Generate {count} test cases now:"""

    def _validate_path_component(self, component: str) -> str:
        """Validate that a path component doesn't contain traversal sequences.

        Args:
            component: Path component to validate

        Returns:
            The validated component

        Raises:
            ValueError: If component contains path traversal sequences or invalid characters
        """
        # Check for path traversal
        if ".." in component:
            raise ValueError(
                f"Path traversal detected in '{component}': contains '..'"
            )

        # Check for path separators
        if "/" in component or "\\" in component:
            raise ValueError(
                f"Path separator detected in '{component}': contains '/' or '\\'"
            )

        # Check if it's an absolute path
        if Path(component).is_absolute():
            raise ValueError(f"Absolute path not allowed: '{component}'")

        # Check for null bytes (common path traversal technique)
        if "\x00" in component:
            raise ValueError(f"Null byte detected in '{component}'")

        # Check for empty or whitespace-only strings
        if not component or not component.strip():
            raise ValueError("Path component cannot be empty or whitespace-only")

        # Check length (reasonable limit to prevent DoS)
        if len(component) > 255:
            raise ValueError(
                f"Path component too long: {len(component)} chars (max 255)"
            )

        return component

    def _validate_data_dir(self, data_dir: Path | str) -> Path:
        """Validate and resolve data directory path.

        Args:
            data_dir: Directory path to validate

        Returns:
            Validated and resolved Path object

        Raises:
            ValueError: If data_dir is invalid
        """
        path = Path(data_dir)

        # For relative paths, just ensure they don't escape
        # For absolute paths, allow but verify they're sensible
        if path.is_absolute():
            # Check it's not a system directory
            dangerous_roots = ["/etc", "/sys", "/proc", "/boot", "/root"]
            path_str = str(path)
            if any(path_str.startswith(root) for root in dangerous_roots):
                raise ValueError(
                    f"Cannot use system directory as data_dir: '{path_str}'"
                )

        return path.resolve()
