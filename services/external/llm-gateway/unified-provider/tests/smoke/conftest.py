"""Pytest configuration for smoke tests."""

import pytest


def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line(
        "markers", "smoke: mark test as a smoke test (fast, critical path)"
    )
    config.addinivalue_line(
        "markers", "performance: mark test as a performance smoke test"
    )
    config.addinivalue_line(
        "markers", "integration: mark test as an integration smoke test"
    )
