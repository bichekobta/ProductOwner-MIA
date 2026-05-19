/* Testing Documentation for Developer Agent

This document provides comprehensive information about testing the developer-agent service.

## Table of Contents

1. [Overview](#overview)
2. [Test Structure](#test-structure)
3. [Running Tests](#running-tests)
4. [Writing Tests](#writing-tests)
5. [Test Categories](#test-categories)
6. [Fixtures and Mocking](#fixtures-and-mocking)
7. [CI/CD Integration](#cicd-integration)
8. [Troubleshooting](#troubleshooting)

## Overview

The developer-agent test suite ensures the reliability and correctness of:
- Documentation generation (code and plan documentation)
- Email template rendering
- Prompt building for LLM interactions
- Graph workflow execution
- Utility functions and helpers

### Test Framework

- **Framework**: pytest 8.3.2
- **Coverage Tool**: pytest-cov (optional)
- **Mocking**: unittest.mock
- **Test Types**: Unit tests, Integration tests

## Test Structure

```
tests/
├── __init__.py
├── README.md                    # This file
├── conftest.py                  # Shared fixtures and configuration
├── pytest.ini                   # Pytest configuration (moved to root)
├── unit/                        # Unit tests
│   ├── __init__.py
│   ├── test_code_documentation.py
│   ├── test_plan_documentation.py
│   ├── test_email_templates.py
│   ├── test_composer_prompt.py
│   └── test_graph_utils.py
├── integration/                 # Integration tests
│   ├── __init__.py
│   └── test_documentation_workflow.py
└── fixtures/                    # Test data and fixtures
    └── __init__.py
```

## Running Tests

### Run All Tests

```bash
# From developer-agent directory
pytest

# With verbose output
pytest -v

# With coverage report
pytest --cov=app --cov-report=html
```

### Run Specific Test Categories

```bash
# Run only unit tests
pytest -m unit

# Run only integration tests
pytest -m integration

# Run specific test file
pytest tests/unit/test_code_documentation.py

# Run specific test class
pytest tests/unit/test_code_documentation.py::TestCodeDocumentation

# Run specific test
pytest tests/unit/test_code_documentation.py::TestCodeDocumentation::test_build_code_documentation_basic
```

### Run Tests with Markers

```bash
# Skip slow tests
pytest -m "not slow"

# Run tests that don't require external services
pytest -m "not requires_minio and not requires_llm"
```

### Run Tests in Docker

```bash
# Execute tests inside the developer-agent container
docker compose exec developer-agent pytest

# Run with coverage
docker compose exec developer-agent pytest --cov=app --cov-report=term
```

## Writing Tests

### Unit Test Example

```python
"""Unit test for a specific function."""
import pytest
from app.documentation_builders.code_documentation import _categorize_files


class TestCodeDocumentation:
    """Test suite for code documentation."""

    def test_categorize_files(self):
        """Test file categorization logic."""
        # Setup
        files = [
            {"path": "package.json", "content": "{}"},
            {"path": "src/models/user.js", "content": ""},
        ]

        # Execute
        categories = _categorize_files(files)

        # Assert
        assert "configuration" in categories
        assert "models" in categories
        assert len(categories["configuration"]) == 1
```

### Integration Test Example

```python
"""Integration test for workflow."""
import pytest
from app.documentation_builders import build_code_documentation


@pytest.mark.integration
class TestDocumentationWorkflow:
    """Integration test suite."""

    def test_complete_flow(self, tmp_path):
        """Test end-to-end documentation generation."""
        # Setup
        files = [
            {"path": "src/app.js", "content": "const app = express();"},
        ]

        # Execute
        result = build_code_documentation(
            workspace_dir=str(tmp_path),
            project_name="Test",
            technical_specifications={},
            files_to_commit=files,
        )

        # Assert
        assert "PROJECT_OVERVIEW.md" in result
        assert "Test" in result["PROJECT_OVERVIEW.md"]
```

### Using Fixtures

```python
def test_with_fixtures(sample_files_to_commit, tmp_workspace):
    """Test using shared fixtures from conftest.py."""
    # sample_files_to_commit and tmp_workspace are automatically injected
    assert len(sample_files_to_commit) > 0
    assert tmp_workspace.exists()
```

## Test Categories

### Unit Tests (`tests/unit/`)

Test individual functions and components in isolation.

**Coverage:**
- `test_code_documentation.py` - Code documentation builder
- `test_plan_documentation.py` - Plan documentation builder
- `test_email_templates.py` - Email template builders
- `test_composer_prompt.py` - Composer prompt builder
- `test_graph_utils.py` - Graph utility functions

**Characteristics:**
- Fast execution (< 1 second per test)
- No external dependencies
- Extensive use of mocks

### Integration Tests (`tests/integration/`)

Test workflows and interactions between components.

**Coverage:**
- `test_documentation_workflow.py` - Complete documentation generation flow

**Characteristics:**
- Slower execution
- May use temporary files/directories
- Tests realistic scenarios

## Fixtures and Mocking

### Available Fixtures (from conftest.py)

#### Temporary Resources
- `tmp_workspace` - Temporary workspace directory
- `tmp_path` - Pytest built-in temporary directory

#### Sample Data
- `sample_project_name` - Standard test project name
- `sample_project_description` - Project description
- `sample_technical_specifications` - Tech specs dict
- `sample_plan_items` - Development plan items
- `sample_files_to_commit` - File list for commit
- `sample_qdrant_chunks` - Qdrant context chunks
- `sample_jira_tasks` - Jira task data
- `sample_confluence_docs` - Confluence documentation
- `sample_minio_artifacts` - MinIO artifacts

#### Mocks
- `mock_agent_state` - Mock LangGraph state
- `mock_llm_response` - Mock LLM response
- `mock_codex_result` - Mock Codex execution result
- `mock_minio_client` - Mock MinIO client
- `mock_github_client` - Mock GitHub client

### Example Using Fixtures

```python
def test_plan_documentation(sample_plan_items, sample_files_to_commit):
    """Test using multiple fixtures."""
    from app.documentation_builders import build_plan_documentation

    result = build_plan_documentation(
        project_name="Test",
        development_plan="",
        plan_items=sample_plan_items,
        completed_items=[item["title"] for item in sample_plan_items],
        technical_specifications={},
        files_to_commit=sample_files_to_commit,
    )

    assert "100%" in result  # All items completed
```

### Creating Custom Fixtures

```python
# In tests/conftest.py or individual test files
import pytest

@pytest.fixture
def custom_test_data():
    """Provide custom test data."""
    return {
        "key": "value",
        "items": [1, 2, 3]
    }

# Use in tests
def test_something(custom_test_data):
    assert custom_test_data["key"] == "value"
```

## Test Markers

### Available Markers

- `@pytest.mark.unit` - Unit test (auto-applied to tests/unit/)
- `@pytest.mark.integration` - Integration test (auto-applied to tests/integration/)
- `@pytest.mark.slow` - Test takes significant time (> 5 seconds)
- `@pytest.mark.requires_minio` - Requires MinIO connection
- `@pytest.mark.requires_llm` - Requires LLM API access
- `@pytest.mark.requires_docker` - Requires Docker

### Using Markers

```python
import pytest

@pytest.mark.slow
@pytest.mark.requires_minio
def test_upload_large_workspace():
    """Test uploading large workspace to MinIO."""
    # This test will be skipped with: pytest -m "not slow"
    pass
```

## CI/CD Integration

### GitHub Actions Example

```yaml
name: Run Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v3

      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: |
          cd services/core/agent-layer/developer-agent
          pip install -r requirements.txt

      - name: Run tests
        run: |
          cd services/core/agent-layer/developer-agent
          pytest -v --cov=app --cov-report=xml

      - name: Upload coverage
        uses: codecov/codecov-action@v3
```

### Pre-commit Hook

```bash
# .git/hooks/pre-commit
#!/bin/bash
cd services/core/agent-layer/developer-agent
pytest -x -m "not slow"
```

## Troubleshooting

### Common Issues

#### Import Errors

**Problem**: `ModuleNotFoundError: No module named 'app'`

**Solution**: Run pytest from the developer-agent root directory:
```bash
cd services/core/agent-layer/developer-agent
pytest
```

#### Fixture Not Found

**Problem**: `fixture 'sample_files_to_commit' not found`

**Solution**: Ensure conftest.py is in the tests/ directory and defines the fixture.

#### Tests Failing in Docker

**Problem**: Tests pass locally but fail in Docker

**Solution**: Check file paths are using `tmp_path` fixture, not hardcoded paths:
```python
# Good
def test_something(tmp_path):
    workspace = tmp_path / "workspace"

# Bad
def test_something():
    workspace = "/tmp/workspace"  # May not exist in container
```

### Debugging Tests

#### Run with Verbose Output

```bash
pytest -vv
```

#### Show Print Statements

```bash
pytest -s
```

#### Drop into Debugger on Failure

```bash
pytest --pdb
```

#### Run Only Failed Tests

```bash
# First run
pytest

# Rerun only failed
pytest --lf
```

## Coverage Goals

### Target Coverage

- **Overall**: > 80%
- **Critical Modules**: > 90%
  - documentation_builders/
  - email_templates/
  - prompts/

### Generate Coverage Report

```bash
# Terminal report
pytest --cov=app --cov-report=term-missing

# HTML report (opens in browser)
pytest --cov=app --cov-report=html
open htmlcov/index.html
```

## Best Practices

### 1. Test Organization

- One test file per module
- Group related tests in classes
- Use descriptive test names: `test_<function>_<scenario>`

### 2. Test Independence

- Each test should be independent
- Use fixtures for setup/teardown
- Don't rely on test execution order

### 3. Assertions

- Use specific assertions
- Include descriptive messages
- Test one thing per test

```python
# Good
assert result["status"] == "completed", f"Expected completed, got {result['status']}"

# Avoid
assert result  # Too vague
```

### 4. Mocking

- Mock external dependencies (APIs, databases)
- Use real implementations for internal logic
- Verify mock calls when behavior matters

```python
from unittest.mock import patch

@patch('app.services.github_client.requests.post')
def test_github_push(mock_post):
    mock_post.return_value.status_code = 200
    # Test code
    mock_post.assert_called_once()
```

## Examples

### Example 1: Testing Documentation Builder

```python
from app.documentation_builders import build_code_documentation

def test_documentation_includes_all_files():
    """Verify documentation includes all provided files."""
    files = [
        {"path": "src/index.js", "content": ""},
        {"path": "package.json", "content": "{}"},
    ]

    result = build_code_documentation(
        workspace_dir="/tmp",
        project_name="Test",
        technical_specifications={},
        files_to_commit=files,
    )

    reference = result["CODE_REFERENCE.md"]
    assert "index.js" in reference
    assert "package.json" in reference
```

### Example 2: Testing Email Templates

```python
from app.email_templates import build_success_email

def test_success_email_with_pr():
    """Test email includes PR information when provided."""
    result = build_success_email(
        project_name="API",
        files_count=10,
        commit_sha="abc123",
        repo_url="https://github.com/test/repo",
        branch_name="main",
        pr_url="https://github.com/test/repo/pull/1",
        pr_number="1"
    )

    assert "pull/1" in result["html_body"]
    assert "#1" in result["text_body"]
```

### Example 3: Testing with Mocks

```python
from unittest.mock import patch, MagicMock

@patch('app.services.graph.graph_utils.get_minio_client')
def test_upload_with_minio(mock_get_client):
    """Test MinIO upload with mocked client."""
    # Setup mock
    mock_client = MagicMock()
    mock_client.put_object.return_value = Mock(version_id="v1")
    mock_get_client.return_value = mock_client

    # Test code that uses MinIO
    # ...

    # Verify mock was called correctly
    assert mock_client.put_object.called
```

## Additional Resources

- [Pytest Documentation](https://docs.pytest.org/)
- [unittest.mock Documentation](https://docs.python.org/3/library/unittest.mock.html)
- [Python Testing Best Practices](https://docs.python-guide.org/writing/tests/)

---

**Last Updated**: 2026-01-07
**Maintainer**: IA-Factory Development Team
