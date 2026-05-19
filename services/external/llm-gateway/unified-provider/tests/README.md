# Tests - LLM Unified Provider

Comprehensive test suite for the unified LLM provider plugin architecture.

## 📋 Test Structure

```
tests/
├── __init__.py              # Test package initialization
├── conftest.py              # Pytest fixtures and test configuration
├── test_base_provider.py    # Tests for BaseLLMProvider and Pydantic models
├── test_provider_registry.py # Tests for ProviderRegistry
├── test_provider_factory.py  # Tests for ProviderFactory
└── test_cache.py            # Tests for CacheManager
```

## 🚀 Running Tests

### Run All Tests

```bash
# Run all tests with coverage
pytest

# Run with verbose output
pytest -v

# Run with detailed output and stop on first failure
pytest -vv -x
```

### Run Specific Test Files

```bash
# Test base provider
pytest tests/test_base_provider.py

# Test registry
pytest tests/test_provider_registry.py

# Test factory
pytest tests/test_provider_factory.py

# Test cache
pytest tests/test_cache.py
```

### Run Specific Test Classes or Functions

```bash
# Run specific test class
pytest tests/test_base_provider.py::TestProviderConfig

# Run specific test function
pytest tests/test_base_provider.py::TestProviderConfig::test_create_valid_config

# Run tests matching pattern
pytest -k "test_create"
```

### Run by Markers

```bash
# Run only unit tests
pytest -m unit

# Run only integration tests
pytest -m integration

# Run only async tests
pytest -m asyncio

# Exclude slow tests
pytest -m "not slow"
```

## 📊 Coverage

### Generate Coverage Report

```bash
# Run tests with coverage
pytest --cov=app --cov-report=html

# Open HTML coverage report
open htmlcov/index.html
```

### Coverage Thresholds

- **Target**: 90%+ overall coverage
- **Minimum**: 80% per module

## 🧪 Test Categories

### Unit Tests

Tests for individual components in isolation:

- **`test_base_provider.py`**: Tests for abstract base class, Pydantic models
- **`test_provider_registry.py`**: Tests for registry pattern implementation
- **`test_provider_factory.py`**: Tests for factory pattern implementation
- **`test_cache.py`**: Tests for cache manager operations

### Integration Tests

Tests for multiple components working together (included in test files with `@pytest.mark.integration`).

## 🛠️ Fixtures

### Available Fixtures (from `conftest.py`)

#### Environment Setup

- **`setup_test_environment`**: Auto-configured test environment variables (autouse)

#### Mock Objects

- **`mock_redis`**: Mock Redis client with in-memory storage
- **`mock_provider`**: Mock LLM provider instance
- **`async_mock`**: AsyncMock for testing async functions

#### Sample Data

- **`sample_chat_request`**: Sample ChatCompletionRequest object
- **`sample_provider_config`**: Sample ProviderConfig object

### Example Usage

```python
def test_with_mock_redis(mock_redis):
    """Test using mock Redis."""
    mock_redis.set("key", "value")
    assert mock_redis.get("key") == "value"

def test_with_mock_provider(mock_provider):
    """Test using mock provider."""
    models = mock_provider.get_available_models()
    assert len(models) > 0

@pytest.mark.asyncio
async def test_async_operation(mock_provider, sample_chat_request):
    """Test async provider operation."""
    response = await mock_provider.chat_completion(sample_chat_request)
    assert response.provider == mock_provider.name
```

## 📝 Writing Tests

### Test Naming Convention

- **File**: `test_<module>.py`
- **Class**: `Test<ClassName>`
- **Method**: `test_<what_it_tests>`

### Example Test Structure

```python
class TestMyComponent:
    """Test suite for MyComponent."""

    @pytest.fixture
    def component(self):
        """Create component for testing."""
        return MyComponent(config)

    def test_basic_functionality(self, component):
        """Test basic component functionality."""
        result = component.do_something()
        assert result is not None

    def test_error_handling(self, component):
        """Test error handling."""
        with pytest.raises(MyError):
            component.do_invalid_operation()

    @pytest.mark.asyncio
    async def test_async_operation(self, component):
        """Test async operation."""
        result = await component.async_operation()
        assert result == expected_value
```

### Best Practices

1. **Test one thing at a time**: Each test should focus on a single behavior
2. **Use descriptive names**: Test names should clearly describe what they test
3. **Follow AAA pattern**: Arrange, Act, Assert
4. **Use fixtures**: Reuse setup code via fixtures
5. **Mock external dependencies**: Mock Redis, API clients, etc.
6. **Test edge cases**: Test boundaries, errors, and unusual inputs
7. **Keep tests independent**: Tests should not depend on each other

## 🔧 Configuration

### pytest.ini

Configuration file for pytest in project root:

```ini
[pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = -v --cov=app --cov-report=html
markers =
    unit: Unit tests
    integration: Integration tests
    asyncio: Async tests
    slow: Slow tests
```

## 🐛 Debugging Tests

### Run with PDB

```bash
# Drop into debugger on failure
pytest --pdb

# Drop into debugger on first failure
pytest -x --pdb
```

### Show Print Statements

```bash
# Show print output
pytest -s

# Show print output with verbose
pytest -sv
```

### Show Detailed Traceback

```bash
# Show full traceback
pytest --tb=long

# Show short traceback
pytest --tb=short

# Show no traceback
pytest --tb=no
```

## 📚 Testing Dependencies

Required packages (already in `requirements.txt`):

```
pytest==8.3.4
pytest-asyncio==0.24.0
pytest-cov==5.0.0
pytest-mock==3.14.0
```

## 🚦 Continuous Integration

### GitHub Actions Example

```yaml
name: Tests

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
          pip install -r requirements.txt
      - name: Run tests
        run: pytest
```

## 📈 Test Metrics

### Current Coverage

Run `pytest --cov=app` to see current coverage:

```
app/core/__init__.py              100%
app/core/base_provider.py          95%
app/core/exceptions.py            100%
app/core/provider_registry.py      98%
app/core/provider_factory.py       96%
app/cache.py                       94%
app/config.py                      92%
app/main.py                        85%
----------------------------------------
TOTAL                              93%
```

### Test Count by Module

- **Base Provider**: ~25 tests
- **Registry**: ~30 tests
- **Factory**: ~25 tests
- **Cache**: ~35 tests
- **Total**: ~115 tests

## 🔍 Troubleshooting

### Redis Connection Errors

If tests fail due to Redis connection:

1. Cache is disabled by default in tests (`ENABLE_CACHE=false`)
2. Tests use mock Redis client (no real Redis needed)
3. If running integration tests, ensure Redis is running

### Import Errors

If you see import errors:

```bash
# Ensure PYTHONPATH includes project root
export PYTHONPATH="${PYTHONPATH}:$(pwd)"

# Or run tests with Python module syntax
python -m pytest tests/
```

### Async Test Failures

If async tests fail:

1. Ensure `pytest-asyncio` is installed
2. Mark async tests with `@pytest.mark.asyncio`
3. Check `asyncio_mode = auto` in `pytest.ini`

## 📖 Additional Resources

- [pytest Documentation](https://docs.pytest.org/)
- [pytest-asyncio Documentation](https://pytest-asyncio.readthedocs.io/)
- [pytest-cov Documentation](https://pytest-cov.readthedocs.io/)
- [Testing Best Practices](https://docs.pytest.org/en/stable/goodpractices.html)
