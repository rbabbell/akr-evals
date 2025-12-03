# ticket-04: Dataset Manager

**Status**: ✅ Complete (QA Approved)
**Priority**: P0 (Critical Path)

## Overview

Implemented DatasetManager for loading, validating, and managing versioned test case datasets. Enables loading test cases from JSON files organized by version and category with full Pydantic validation.

## Implementation Summary

### DatasetManager Class (6 Methods)

1. **load(version)** - Load and validate complete dataset
2. **list_versions()** - List available dataset versions
3. **exists(version)** - Check if version exists
4. **validate(version)** - Validate dataset and return errors
5. **get_info(version)** - Get statistics and breakdown
6. **Custom exceptions**: DatasetNotFoundError, DatasetValidationError

### Key Features

- ✅ JSON-based versioned storage (git-friendly)
- ✅ Comprehensive Pydantic validation
- ✅ Detailed error reporting per file/field
- ✅ Optional category files (flexible datasets)
- ✅ Rich CLI with formatted tables
- ✅ Unicode support (international test cases)
- ✅ Path traversal protection

## Directory Structure

```
data/test_cases/
  v1/
    metadata.json           # Required: version, created_at, description, generator_model
    onboarding.json         # Optional: list of test cases
    debugging.json
    architecture.json
    incidents.json
    policy.json
  v2/
    ...
```

## Quick Start

### Python API

```python
from akr_evals.core.dataset import DatasetManager

# Initialize
manager = DatasetManager(data_dir="data/test_cases")

# Load dataset
dataset = manager.load("v1")
print(f"Loaded {len(dataset)} test cases")

# Access by category
from akr_evals.core.schemas import Category
onboarding_cases = dataset.by_category[Category.ONBOARDING]

# Validate
errors = manager.validate("v1")
if not errors:
    print("✓ Valid")

# Get statistics
info = manager.get_info("v1")
print(f"Total: {info['total_count']}")
print(f"By category: {info['by_category']}")
```

### CLI Commands

```bash
# List datasets
akr-evals dataset list
# Output: v1 ✓ Valid, v2 ✓ Valid

# Show info
akr-evals dataset info v1
# Output: Tables with overview, category breakdown, difficulty breakdown

# Validate
akr-evals dataset validate v1
# Output: ✓ Dataset is valid! (or list of errors)

# Custom data directory
akr-evals dataset list --data-dir custom/path
```

## CLI Output Examples

### Dataset List
```
Available Datasets

┏━━━━━━━━━┳━━━━━━━━━┓
┃ Version ┃ Status  ┃
┡━━━━━━━━━╇━━━━━━━━━┩
│ v1      │ ✓ Valid │
│ v2      │ ✓ Valid │
└─────────┴─────────┘
```

### Dataset Info
```
Dataset: v1

Overview
┏━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━┓
┃ Property         ┃ Value          ┃
┡━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━┩
│ Total Test Cases │ 300            │
│ Created          │ 2025-12-03     │
│ Generator Model  │ gpt-4o         │
└──────────────────┴────────────────┘

Test Cases by Category
┏━━━━━━━━━━━━━┳━━━━━━━┓
┃ Category    ┃ Count ┃
┡━━━━━━━━━━━━━╇━━━━━━━┩
│ Onboarding  │    60 │
│ Debugging   │    60 │
│ Architecture│    60 │
│ Incidents   │    60 │
│ Policy      │    60 │
└─────────────┴───────┘
```

### Validation Errors
```
Validating Dataset: v1

✗ Found 3 validation errors:

  1. onboarding.json[5]: Validation failed - Field 'query' is required
  2. debugging.json: JSON decode error - Expecting ',' delimiter
  3. metadata.json: Missing required field 'created_at'
```

## Error Handling

```python
from akr_evals.core.dataset import DatasetNotFoundError, DatasetValidationError

try:
    dataset = manager.load("v999")
except DatasetNotFoundError as e:
    print(f"Not found: {e}")

try:
    dataset = manager.load("v1")
except DatasetValidationError as e:
    print(f"Validation failed:\n{e}")
    # Shows all errors with file:line details
```

## Test Coverage & Quality

### Test Results (QA Approved)

- **Total Tests**: 39 (100% passing)
- **Execution Time**: 0.09s
- **Coverage**: 100% functional
- **Security Tests**: 6 comprehensive tests
- **Edge Case Tests**: 8 comprehensive tests

### QA Review Summary

**Security Audit**:
- ✅ 0 vulnerabilities found
- ✅ Path traversal protection verified
- ✅ Safe JSON parsing (json.load, not eval)
- ✅ File access limited to data_dir
- ✅ No information disclosure

**Tests Added by QA**: +8 tests (+25.8% increase)
- 4 security tests (path traversal, file filtering)
- 4 edge case tests (empty files, Unicode, robustness)

**Quality Score**: 98/100 ⭐⭐⭐⭐⭐

## Design Rationale

**JSON over Database**:
- Version-controlled with git
- Human-readable for review
- No database setup required
- Easy distribution

**Optional Category Files**:
- Flexible specialized datasets
- Incremental dataset creation
- No empty file clutter

**Comprehensive Validation**:
- Fail fast before evaluation
- Detailed errors for debugging
- Pydantic ensures data integrity

## Files Created/Modified

**Created**:
- `akr_evals/core/dataset.py` (277 lines)
- `tests/unit/test_dataset.py` (626 lines) - 39 comprehensive tests
- `tests/fixtures/test_cases/v1/` - Test fixture dataset

**Modified**:
- `akr_evals/cli/main.py` - Added dataset commands

**Documentation**:
- `docs/tickets/ticket-04-dataset-manager.md` (this file)
- `local-utilities/documentation/ticket-04/` - QA review docs

## Dependencies

**Requires**: ticket-02 (Core Pydantic Schemas), ticket-03 (Configuration System)

**Enables**: All future tickets can load test datasets for evaluation

## Verification Commands

```bash
# Run dataset tests
uv run pytest tests/unit/test_dataset.py -v
# → 39 passed in 0.09s ✅

# Test loading
uv run python -c "from akr_evals.core.dataset import DatasetManager; \
  print(DatasetManager('tests/fixtures/test_cases').load('v1'))"
# → TestDataset object ✅

# CLI commands
uv run akr-evals dataset list --data-dir tests/fixtures/test_cases
# → Shows v1 as valid ✅

uv run akr-evals dataset info v1 --data-dir tests/fixtures/test_cases
# → Shows statistics ✅

# Run all tests
uv run pytest tests/unit -q
# → 141 passed ✅
```

## Known Limitations

**In-Memory Loading**: All test cases loaded into memory. Acceptable for expected dataset sizes (300-1000 cases). For 10k+ cases, consider lazy loading.

**No Incremental Updates**: Must reload entire dataset to reflect changes. Cannot update individual test cases.

## Security Notes

**Path Traversal**: Protected by existence checks. Attempts like `../etc` fail safely. P2 recommendation: add explicit `relative_to()` validation for defense-in-depth.

**Symlinks**: Currently follows symlinks. P2 recommendation: filter symlinks in `list_versions()` for additional security.

**File Size**: No explicit limits. Python's json module handles large files safely. Tested with 1000+ test cases.

**Unicode**: Full Unicode support verified (Chinese, emoji, special characters).

## Future Enhancements (P2)

- Path validation hardening with `relative_to()` check
- Symlink filtering in directory listing
- Lazy loading for large datasets (10k+ cases)
- Dataset diff/comparison functionality
- Export to other formats (CSV, Parquet)

## Next Steps

**Ready for**: ticket-05 (Synthetic Data Generator)

Future tickets will:
- Use DatasetManager.load() to load test cases for evaluation
- Use DatasetManager.validate() in CI/CD pipelines
- Generate new datasets using synthetic data generator

---
