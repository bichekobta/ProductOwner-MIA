"""Performance benchmarks for the unified provider.

These benchmarks measure:
- Request latency by provider
- Throughput (requests/second)
- Cache performance
- Memory usage
- Concurrent request handling

Usage:
    pytest tests/benchmarks/ -v --benchmark-only
    pytest tests/benchmarks/ -v --benchmark-compare
"""

import time
import asyncio
from unittest.mock import MagicMock, patch
import pytest

from app.core import (
    BaseLLMProvider,
    ChatCompletionRequest,
    ChatCompletionResponse,
    Choice,
    Message,
    ProviderConfig,
    Usage,
)


# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def sample_request():
    """Create a sample chat request for benchmarking."""
    return ChatCompletionRequest(
        model="test-model",
        messages=[
            Message(role="user", content="Hello, this is a test message for benchmarking.")
        ],
        temperature=0.7,
        max_tokens=100,
    )


@pytest.fixture
def mock_provider():
    """Create a mock provider for benchmarking."""
    from tests.conftest import MockProvider

    config = ProviderConfig(
        name="benchmark-provider",
        api_key="test-key",
        timeout_seconds=30.0,
        cache_enabled=False,
    )

    return MockProvider(config)


# ============================================================================
# LATENCY BENCHMARKS
# ============================================================================


class TestLatencyBenchmarks:
    """Benchmarks for request latency."""

    @pytest.mark.benchmark
    def test_chat_completion_latency(self, benchmark, mock_provider, sample_request):
        """Benchmark chat completion latency."""

        async def run_completion():
            return await mock_provider.chat_completion(sample_request)

        # Run benchmark
        result = benchmark(lambda: asyncio.run(run_completion()))

        assert result is not None

    @pytest.mark.benchmark
    def test_health_check_latency(self, benchmark, mock_provider):
        """Benchmark health check latency."""

        async def run_health_check():
            return await mock_provider.health_check()

        result = benchmark(lambda: asyncio.run(run_health_check()))

        assert result is not None


# ============================================================================
# CACHE BENCHMARKS
# ============================================================================


class TestCacheBenchmarks:
    """Benchmarks for cache operations."""

    @pytest.mark.benchmark
    def test_cache_key_generation(self, benchmark):
        """Benchmark cache key generation."""
        from app.cache import CacheManager

        with patch("app.cache.redis.from_url"):
            cache = CacheManager()

        request_data = {
            "model": "test-model",
            "messages": [{"role": "user", "content": "Test"}],
            "temperature": 0.7,
        }

        result = benchmark(cache.generate_key, "groq", request_data)

        assert result.startswith("llm:unified:groq:")

    @pytest.mark.benchmark
    def test_cache_get_performance(self, benchmark):
        """Benchmark cache get operation."""
        from app.cache import CacheManager

        # Create cache with mock Redis
        with patch("app.cache.redis.from_url") as mock_redis_conn:
            mock_redis = MagicMock()
            mock_redis.get.return_value = None
            mock_redis_conn.return_value = mock_redis

            cache = CacheManager()

            result = benchmark(cache.get, "llm:unified:groq:test123")

        assert result is None  # Cache miss


# ============================================================================
# THROUGHPUT BENCHMARKS
# ============================================================================


class TestThroughputBenchmarks:
    """Benchmarks for request throughput."""

    @pytest.mark.benchmark
    @pytest.mark.slow
    def test_sequential_requests(self, benchmark, mock_provider, sample_request):
        """Benchmark throughput for sequential requests."""

        async def run_sequential():
            results = []
            for _ in range(10):
                result = await mock_provider.chat_completion(sample_request)
                results.append(result)
            return results

        results = benchmark(lambda: asyncio.run(run_sequential()))

        assert len(results) == 10

    @pytest.mark.benchmark
    @pytest.mark.slow
    def test_concurrent_requests(self, benchmark, mock_provider, sample_request):
        """Benchmark throughput for concurrent requests."""

        async def run_concurrent():
            tasks = [
                mock_provider.chat_completion(sample_request)
                for _ in range(10)
            ]
            return await asyncio.gather(*tasks)

        results = benchmark(lambda: asyncio.run(run_concurrent()))

        assert len(results) == 10


# ============================================================================
# PROVIDER COMPARISON BENCHMARKS
# ============================================================================


class TestProviderComparison:
    """Benchmarks comparing different providers (mocked)."""

    @pytest.fixture
    def providers(self):
        """Create mock providers for each type."""
        providers = {}

        for name in ["groq", "deepseek", "gemini", "anthropic"]:
            config = ProviderConfig(
                name=name,
                api_key="test-key",
                timeout_seconds=30.0,
                cache_enabled=False,
            )

            from tests.conftest import MockProvider
            providers[name] = MockProvider(config)

        return providers

    @pytest.mark.benchmark
    def test_groq_provider_latency(self, benchmark, providers, sample_request):
        """Benchmark Groq provider (mocked)."""

        async def run():
            return await providers["groq"].chat_completion(sample_request)

        result = benchmark(lambda: asyncio.run(run()))
        assert result.provider == "groq"

    @pytest.mark.benchmark
    def test_deepseek_provider_latency(self, benchmark, providers, sample_request):
        """Benchmark DeepSeek provider (mocked)."""

        async def run():
            return await providers["deepseek"].chat_completion(sample_request)

        result = benchmark(lambda: asyncio.run(run()))
        assert result.provider == "deepseek"

    @pytest.mark.benchmark
    def test_gemini_provider_latency(self, benchmark, providers, sample_request):
        """Benchmark Gemini provider (mocked)."""

        async def run():
            return await providers["gemini"].chat_completion(sample_request)

        result = benchmark(lambda: asyncio.run(run()))
        assert result.provider == "gemini"

    @pytest.mark.benchmark
    def test_anthropic_provider_latency(self, benchmark, providers, sample_request):
        """Benchmark Anthropic provider (mocked)."""

        async def run():
            return await providers["anthropic"].chat_completion(sample_request)

        result = benchmark(lambda: asyncio.run(run()))
        assert result.provider == "anthropic"


# ============================================================================
# MEMORY BENCHMARKS
# ============================================================================


class TestMemoryBenchmarks:
    """Benchmarks for memory usage."""

    @pytest.mark.benchmark
    @pytest.mark.slow
    def test_memory_usage_single_request(self, benchmark, mock_provider, sample_request):
        """Benchmark memory usage for single request."""
        import tracemalloc

        def run_with_memory_tracking():
            tracemalloc.start()

            async def run():
                return await mock_provider.chat_completion(sample_request)

            result = asyncio.run(run())

            current, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            return result, current, peak

        result, current, peak = benchmark(run_with_memory_tracking)

        # Log memory usage (for reference)
        print(f"\nMemory usage: current={current/1024:.2f}KB, peak={peak/1024:.2f}KB")

        assert result is not None

    @pytest.mark.benchmark
    @pytest.mark.slow
    def test_memory_usage_multiple_requests(self, benchmark, mock_provider, sample_request):
        """Benchmark memory usage for multiple sequential requests."""
        import tracemalloc

        def run_with_memory_tracking():
            tracemalloc.start()

            async def run():
                results = []
                for _ in range(100):
                    result = await mock_provider.chat_completion(sample_request)
                    results.append(result)
                return results

            results = asyncio.run(run())

            current, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            return results, current, peak

        results, current, peak = benchmark(run_with_memory_tracking)

        # Log memory usage
        print(f"\nMemory for 100 requests: current={current/1024:.2f}KB, peak={peak/1024:.2f}KB")

        assert len(results) == 100


# ============================================================================
# STRESS TESTS
# ============================================================================


class TestStressTests:
    """Stress tests for the system."""

    @pytest.mark.benchmark
    @pytest.mark.slow
    def test_stress_high_concurrency(self, benchmark, mock_provider, sample_request):
        """Stress test with high concurrency."""

        async def run_stress():
            # Simulate 100 concurrent requests
            tasks = [
                mock_provider.chat_completion(sample_request)
                for _ in range(100)
            ]
            return await asyncio.gather(*tasks, return_exceptions=True)

        results = benchmark(lambda: asyncio.run(run_stress()))

        # Count successes
        successes = sum(1 for r in results if isinstance(r, ChatCompletionResponse))

        print(f"\nStress test: {successes}/100 successful")

        assert successes > 90  # At least 90% success rate

    @pytest.mark.benchmark
    @pytest.mark.slow
    def test_stress_sustained_load(self, benchmark, mock_provider, sample_request):
        """Stress test with sustained load."""

        async def run_sustained():
            total_requests = 500
            batch_size = 50
            results = []

            for _ in range(total_requests // batch_size):
                tasks = [
                    mock_provider.chat_completion(sample_request)
                    for _ in range(batch_size)
                ]
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                results.extend(batch_results)

            return results

        results = benchmark(lambda: asyncio.run(run_sustained()))

        successes = sum(1 for r in results if isinstance(r, ChatCompletionResponse))

        print(f"\nSustained load: {successes}/500 successful")

        assert successes > 450  # At least 90% success rate
