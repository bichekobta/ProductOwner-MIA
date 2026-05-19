"""Smoke Tests for Post-Deployment Validation.

Smoke tests are fast, critical-path tests that validate the system
is functioning correctly after deployment. These tests run against
a live environment (staging or production) to ensure:

1. Service is reachable
2. Health checks pass
3. Basic API functionality works
4. Critical integrations are healthy

Usage:
    pytest tests/smoke/ -v
    pytest tests/smoke/ -v --target=https://llm-staging.ai-factory.internal
"""
