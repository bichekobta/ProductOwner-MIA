"""Smoke Tests - Post-Deployment Validation.

These tests validate the deployed service is working correctly.
They are designed to be fast (<30s total) and cover critical paths.

Usage:
    # Against staging
    TARGET_URL=https://llm-staging.ai-factory.internal pytest tests/smoke/ -v

    # Against production
    TARGET_URL=https://llm.ai-factory.com pytest tests/smoke/ -v

    # With Docker Compose
    docker-compose -f docker-compose.staging.yml run smoke-tests
"""

import os
import time
import pytest
import requests
from typing import Dict, Any


# =============================================================================
# CONFIGURATION
# =============================================================================

TARGET_URL = os.getenv("TARGET_URL", "http://localhost:8000")
TIMEOUT_SECONDS = 10
MAX_RETRIES = 3


# =============================================================================
# FIXTURES
# =============================================================================


@pytest.fixture(scope="module")
def base_url():
    """Get the target URL for smoke tests."""
    return TARGET_URL


@pytest.fixture(scope="module")
def session():
    """Create a requests session with retries."""
    session = requests.Session()
    session.headers.update({"Content-Type": "application/json"})

    # Add retry logic
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    retry_strategy = Retry(
        total=MAX_RETRIES,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
    )

    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    return session


# =============================================================================
# SMOKE TESTS - CRITICAL PATH
# =============================================================================


@pytest.mark.smoke
class TestServiceAvailability:
    """Test that the service is reachable and responding."""

    def test_service_is_reachable(self, base_url, session):
        """Test that the service responds to requests."""
        response = session.get(f"{base_url}/health", timeout=TIMEOUT_SECONDS)

        assert response.status_code == 200, f"Service not reachable: {response.status_code}"

    def test_service_responds_within_timeout(self, base_url, session):
        """Test that the service responds quickly."""
        start_time = time.time()
        response = session.get(f"{base_url}/health", timeout=TIMEOUT_SECONDS)
        elapsed = time.time() - start_time

        assert elapsed < 5.0, f"Service took too long to respond: {elapsed:.2f}s"
        assert response.status_code == 200


@pytest.mark.smoke
class TestHealthChecks:
    """Test that health check endpoints are working."""

    def test_health_endpoint_returns_healthy(self, base_url, session):
        """Test that /health endpoint reports healthy status."""
        response = session.get(f"{base_url}/health", timeout=TIMEOUT_SECONDS)

        assert response.status_code == 200
        data = response.json()

        assert "status" in data
        assert data["status"] in ["healthy", "degraded"], \
            f"Unexpected health status: {data.get('status')}"

    def test_providers_are_configured(self, base_url, session):
        """Test that at least one provider is configured."""
        response = session.get(f"{base_url}/health", timeout=TIMEOUT_SECONDS)

        assert response.status_code == 200
        data = response.json()

        assert "total_providers" in data
        assert data["total_providers"] > 0, "No providers configured"

    def test_cache_is_available(self, base_url, session):
        """Test that cache is available (if enabled)."""
        response = session.get(f"{base_url}/health", timeout=TIMEOUT_SECONDS)

        assert response.status_code == 200
        data = response.json()

        # Cache might be disabled in some environments
        if "cache" in data:
            cache_status = data["cache"].get("status")
            # Allow "unavailable" in case cache is disabled
            assert cache_status in ["healthy", "unavailable"], \
                f"Cache in bad state: {cache_status}"


@pytest.mark.smoke
class TestCriticalEndpoints:
    """Test that critical API endpoints are working."""

    def test_root_endpoint(self, base_url, session):
        """Test root endpoint returns service info."""
        response = session.get(f"{base_url}/", timeout=TIMEOUT_SECONDS)

        assert response.status_code == 200
        data = response.json()

        assert "service" in data
        assert "version" in data

    def test_providers_endpoint(self, base_url, session):
        """Test /providers endpoint returns provider list."""
        response = session.get(f"{base_url}/providers", timeout=TIMEOUT_SECONDS)

        assert response.status_code == 200
        data = response.json()

        assert "providers" in data
        assert len(data["providers"]) > 0, "No providers available"

    def test_models_endpoint(self, base_url, session):
        """Test /models endpoint returns model list."""
        response = session.get(f"{base_url}/models", timeout=TIMEOUT_SECONDS)

        assert response.status_code == 200
        data = response.json()

        assert "object" in data
        assert data["object"] == "list"
        assert "data" in data
        assert len(data["data"]) > 0, "No models available"


@pytest.mark.smoke
class TestChatCompletionAPI:
    """Test that chat completion endpoint is working (with mocked/minimal request)."""

    def test_chat_completion_endpoint_exists(self, base_url, session):
        """Test that chat completion endpoint exists and accepts requests."""
        # Use a minimal request that should work even without API keys
        # (will use mocks if keys not configured)
        payload = {
            "provider": "groq",
            "model": "llama-3.1-8b-instant",
            "messages": [{"role": "user", "content": "Hi"}],
            "max_tokens": 5
        }

        response = session.post(
            f"{base_url}/chat/completions",
            json=payload,
            timeout=TIMEOUT_SECONDS
        )

        # Accept both success (200) and service unavailable (503) if no API keys
        assert response.status_code in [200, 503], \
            f"Unexpected status code: {response.status_code}"

        # If 503, ensure it's because of missing API key, not other error
        if response.status_code == 503:
            data = response.json()
            detail = data.get("detail", "").lower()
            assert any(keyword in detail for keyword in ["provider", "api key", "unavailable"]), \
                f"Unexpected 503 error: {detail}"

    def test_chat_completion_validation_works(self, base_url, session):
        """Test that request validation is working."""
        # Send invalid request (missing required fields)
        invalid_payload = {
            "provider": "groq",
            # Missing: model, messages
        }

        response = session.post(
            f"{base_url}/chat/completions",
            json=invalid_payload,
            timeout=TIMEOUT_SECONDS
        )

        # Should return 422 (validation error)
        assert response.status_code == 422, \
            f"Validation not working: {response.status_code}"


@pytest.mark.smoke
class TestCacheEndpoints:
    """Test that cache endpoints are accessible (if cache enabled)."""

    def test_cache_stats_endpoint(self, base_url, session):
        """Test that cache stats endpoint is accessible."""
        response = session.get(f"{base_url}/cache/stats", timeout=TIMEOUT_SECONDS)

        # Accept 200 (cache enabled) or 503 (cache disabled)
        assert response.status_code in [200, 503], \
            f"Unexpected status: {response.status_code}"

        if response.status_code == 200:
            data = response.json()
            # Basic structure check
            assert isinstance(data, dict)


@pytest.mark.smoke
class TestMetricsEndpoint:
    """Test that metrics endpoint is accessible."""

    def test_metrics_endpoint_exists(self, base_url, session):
        """Test that /metrics endpoint exists."""
        # Metrics usually on different port (9090), but test if available
        try:
            response = session.get(f"{base_url}/metrics", timeout=TIMEOUT_SECONDS)
            # Accept 200 (metrics enabled) or 404 (not exposed on this port)
            assert response.status_code in [200, 404, 405]
        except requests.exceptions.RequestException:
            # Metrics might be on different port, that's OK
            pytest.skip("Metrics endpoint not on main port (expected)")


@pytest.mark.smoke
class TestErrorHandling:
    """Test that error handling is working correctly."""

    def test_404_for_unknown_endpoint(self, base_url, session):
        """Test that unknown endpoints return 404."""
        response = session.get(
            f"{base_url}/this-endpoint-does-not-exist",
            timeout=TIMEOUT_SECONDS
        )

        assert response.status_code == 404

    def test_405_for_wrong_method(self, base_url, session):
        """Test that wrong HTTP method returns 405."""
        # GET on POST-only endpoint
        response = session.get(
            f"{base_url}/chat/completions",
            timeout=TIMEOUT_SECONDS
        )

        assert response.status_code == 405

    def test_422_for_invalid_json(self, base_url, session):
        """Test that invalid JSON returns appropriate error."""
        response = session.post(
            f"{base_url}/chat/completions",
            data="not valid json",
            headers={"Content-Type": "application/json"},
            timeout=TIMEOUT_SECONDS
        )

        # Should return 422 (validation error) or 400 (bad request)
        assert response.status_code in [400, 422]


# =============================================================================
# SMOKE TESTS - PERFORMANCE
# =============================================================================


@pytest.mark.smoke
@pytest.mark.performance
class TestBasicPerformance:
    """Test basic performance characteristics."""

    def test_health_check_latency(self, base_url, session):
        """Test that health check responds quickly."""
        latencies = []

        for _ in range(5):
            start_time = time.time()
            response = session.get(f"{base_url}/health", timeout=TIMEOUT_SECONDS)
            latency = time.time() - start_time

            assert response.status_code == 200
            latencies.append(latency)

        avg_latency = sum(latencies) / len(latencies)
        max_latency = max(latencies)

        # Health check should be fast
        assert avg_latency < 1.0, f"Average latency too high: {avg_latency:.2f}s"
        assert max_latency < 2.0, f"Max latency too high: {max_latency:.2f}s"

        print(f"\nHealth check latency: avg={avg_latency:.3f}s, max={max_latency:.3f}s")

    def test_api_endpoints_respond_quickly(self, base_url, session):
        """Test that API endpoints respond within acceptable time."""
        endpoints = ["/", "/providers", "/models"]

        for endpoint in endpoints:
            start_time = time.time()
            response = session.get(f"{base_url}{endpoint}", timeout=TIMEOUT_SECONDS)
            latency = time.time() - start_time

            assert response.status_code == 200, f"{endpoint} failed"
            assert latency < 3.0, f"{endpoint} too slow: {latency:.2f}s"


# =============================================================================
# SMOKE TESTS - INTEGRATION
# =============================================================================


@pytest.mark.smoke
@pytest.mark.integration
class TestServiceIntegration:
    """Test that service integrations are working."""

    def test_at_least_one_provider_healthy(self, base_url, session):
        """Test that at least one LLM provider is healthy."""
        response = session.get(f"{base_url}/health", timeout=TIMEOUT_SECONDS)

        assert response.status_code == 200
        data = response.json()

        if "providers" in data and isinstance(data["providers"], dict):
            healthy_count = sum(
                1 for p in data["providers"].values()
                if isinstance(p, dict) and p.get("status") == "healthy"
            )

            # In production, require at least one healthy provider
            # In staging/dev, this might not be enforced
            if os.getenv("APP_ENV") == "production":
                assert healthy_count > 0, "No healthy providers in production!"
            else:
                # Just log warning for non-prod
                if healthy_count == 0:
                    print("\nWARNING: No healthy providers (might be expected in test env)")


# =============================================================================
# SUMMARY FIXTURE
# =============================================================================


@pytest.fixture(scope="session", autouse=True)
def print_smoke_test_summary(request):
    """Print summary after all smoke tests complete."""
    yield

    print("\n" + "="*70)
    print("SMOKE TEST SUMMARY")
    print("="*70)
    print(f"Target URL: {TARGET_URL}")
    print(f"Environment: {os.getenv('APP_ENV', 'unknown')}")
    print(f"Timeout: {TIMEOUT_SECONDS}s")
    print(f"Max Retries: {MAX_RETRIES}")
    print("="*70)
