"""Tests for CacheManager.

This module tests the Redis-based caching layer shared across all LLM providers.
"""

import json
from unittest.mock import MagicMock, patch

import pytest
import redis

from app.cache import CacheManager


# ============================================================================
# CACHE MANAGER TESTS
# ============================================================================


class TestCacheManager:
    """Test suite for CacheManager."""

    @pytest.fixture
    def cache_manager_disabled(self, monkeypatch):
        """Create a cache manager with caching disabled."""
        monkeypatch.setenv("ENABLE_CACHE", "false")
        return CacheManager()

    @pytest.fixture
    def cache_manager_enabled(self, monkeypatch, mock_redis):
        """Create a cache manager with caching enabled and mocked Redis."""
        monkeypatch.setenv("ENABLE_CACHE", "true")
        monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/15")
        monkeypatch.setenv("CACHE_TTL_SECONDS", "60")

        with patch("app.cache.redis.from_url", return_value=mock_redis):
            cache = CacheManager()
            return cache

    def test_cache_manager_disabled(self, cache_manager_disabled):
        """Test that cache manager respects disabled flag."""
        cache = cache_manager_disabled

        assert cache.enabled is False
        assert cache.redis_client is None

    def test_cache_manager_enabled(self, cache_manager_enabled):
        """Test that cache manager is enabled with Redis."""
        cache = cache_manager_enabled

        assert cache.enabled is True
        assert cache.redis_client is not None
        assert cache.ttl_seconds == 60

    def test_cache_manager_connection_failure(self, monkeypatch):
        """Test that connection failure disables cache gracefully."""
        monkeypatch.setenv("ENABLE_CACHE", "true")

        # Mock Redis connection to fail
        mock_redis = MagicMock()
        mock_redis.ping.side_effect = redis.ConnectionError("Connection failed")

        with patch("app.cache.redis.from_url", return_value=mock_redis):
            cache = CacheManager()

            # Should disable cache on connection failure
            assert cache.enabled is False
            assert cache.redis_client is None

    def test_generate_key_basic(self, cache_manager_enabled):
        """Test basic cache key generation."""
        cache = cache_manager_enabled

        key = cache.generate_key(
            provider="groq",
            request_data={
                "model": "llama-3.3-70b-versatile",
                "messages": [{"role": "user", "content": "Hello"}],
                "temperature": 0.7,
                "max_tokens": 100,
            },
        )

        # Key should have correct format
        assert key.startswith("llm:unified:groq:")
        assert len(key.split(":")) == 4

        # Hash portion should be 16 characters
        hash_part = key.split(":")[-1]
        assert len(hash_part) == 16

    def test_generate_key_deterministic(self, cache_manager_enabled):
        """Test that same input produces same key."""
        cache = cache_manager_enabled

        request_data = {
            "model": "test-model",
            "messages": [{"role": "user", "content": "Test"}],
            "temperature": 0.5,
        }

        key1 = cache.generate_key("groq", request_data)
        key2 = cache.generate_key("groq", request_data)

        assert key1 == key2

    def test_generate_key_different_inputs(self, cache_manager_enabled):
        """Test that different inputs produce different keys."""
        cache = cache_manager_enabled

        key1 = cache.generate_key(
            "groq", {"model": "model-1", "messages": [{"role": "user", "content": "A"}]}
        )

        key2 = cache.generate_key(
            "groq", {"model": "model-1", "messages": [{"role": "user", "content": "B"}]}
        )

        assert key1 != key2

    def test_generate_key_different_providers(self, cache_manager_enabled):
        """Test that same request for different providers produces different keys."""
        cache = cache_manager_enabled

        request_data = {
            "model": "test-model",
            "messages": [{"role": "user", "content": "Test"}],
        }

        key_groq = cache.generate_key("groq", request_data)
        key_deepseek = cache.generate_key("deepseek", request_data)

        assert key_groq != key_deepseek
        assert "groq" in key_groq
        assert "deepseek" in key_deepseek

    def test_get_cache_disabled(self, cache_manager_disabled):
        """Test that get returns None when cache is disabled."""
        cache = cache_manager_disabled

        result = cache.get("any:key")

        assert result is None

    def test_get_cache_miss(self, cache_manager_enabled, mock_redis):
        """Test cache miss returns None."""
        cache = cache_manager_enabled

        # Mock Redis to return None (cache miss)
        mock_redis.get.return_value = None

        result = cache.get("llm:unified:groq:abc123")

        assert result is None

    def test_get_cache_hit(self, cache_manager_enabled, mock_redis):
        """Test cache hit returns stored value."""
        cache = cache_manager_enabled

        # Prepare cached data
        cached_data = {
            "id": "chat-123",
            "model": "test-model",
            "choices": [{"message": {"role": "assistant", "content": "Hello!"}}],
        }

        # Mock Redis to return cached data
        mock_redis.get.return_value = json.dumps(cached_data)

        result = cache.get("llm:unified:groq:abc123")

        assert result is not None
        assert result["id"] == "chat-123"
        assert result["model"] == "test-model"

    def test_get_corrupted_cache_data(self, cache_manager_enabled, mock_redis):
        """Test that corrupted cache data is handled gracefully."""
        cache = cache_manager_enabled

        # Mock Redis to return invalid JSON
        mock_redis.get.return_value = "invalid-json{{{["

        result = cache.get("llm:unified:groq:abc123")

        # Should return None and delete corrupted entry
        assert result is None
        mock_redis.delete.assert_called_once()

    def test_get_redis_error(self, cache_manager_enabled, mock_redis):
        """Test that Redis errors are handled gracefully."""
        cache = cache_manager_enabled

        # Mock Redis to raise error
        mock_redis.get.side_effect = redis.RedisError("Redis error")

        result = cache.get("llm:unified:groq:abc123")

        # Should return None without crashing
        assert result is None

    def test_set_cache_disabled(self, cache_manager_disabled):
        """Test that set returns False when cache is disabled."""
        cache = cache_manager_disabled

        result = cache.set("any:key", {"data": "value"})

        assert result is False

    def test_set_cache_success(self, cache_manager_enabled, mock_redis):
        """Test successful cache set operation."""
        cache = cache_manager_enabled

        data = {"id": "chat-123", "model": "test-model"}

        result = cache.set("llm:unified:groq:abc123", data)

        assert result is True
        mock_redis.setex.assert_called_once()

        # Verify setex was called with correct parameters
        call_args = mock_redis.setex.call_args
        assert call_args[0][0] == "llm:unified:groq:abc123"  # key
        assert call_args[0][1] == 60  # TTL from test env
        # call_args[0][2] is the JSON string

    def test_set_with_ttl(self, cache_manager_enabled, mock_redis):
        """Test that cache set uses configured TTL."""
        cache = cache_manager_enabled
        cache.ttl_seconds = 300

        cache.set("test:key", {"data": "value"})

        # Verify TTL was passed correctly
        call_args = mock_redis.setex.call_args
        assert call_args[0][1] == 300

    def test_set_non_serializable_data(self, cache_manager_enabled, mock_redis):
        """Test that non-JSON-serializable data is handled."""
        cache = cache_manager_enabled

        # Create non-serializable object
        class CustomObject:
            pass

        data = {"obj": CustomObject()}

        result = cache.set("test:key", data)

        # Should return False (unable to serialize)
        assert result is False

    def test_set_redis_error(self, cache_manager_enabled, mock_redis):
        """Test that Redis errors during set are handled."""
        cache = cache_manager_enabled

        # Mock Redis to raise error
        mock_redis.setex.side_effect = redis.RedisError("Redis error")

        result = cache.set("test:key", {"data": "value"})

        assert result is False

    def test_delete_cache_disabled(self, cache_manager_disabled):
        """Test that delete returns False when cache is disabled."""
        cache = cache_manager_disabled

        result = cache.delete("any:key")

        assert result is False

    def test_delete_existing_key(self, cache_manager_enabled, mock_redis):
        """Test deleting an existing key."""
        cache = cache_manager_enabled

        # Mock Redis to return 1 (key deleted)
        mock_redis.delete.return_value = 1

        result = cache.delete("llm:unified:groq:abc123")

        assert result is True
        mock_redis.delete.assert_called_once_with("llm:unified:groq:abc123")

    def test_delete_nonexistent_key(self, cache_manager_enabled, mock_redis):
        """Test deleting a non-existent key."""
        cache = cache_manager_enabled

        # Mock Redis to return 0 (key not found)
        mock_redis.delete.return_value = 0

        result = cache.delete("llm:unified:groq:nonexistent")

        assert result is False

    def test_clear_pattern_cache_disabled(self, cache_manager_disabled):
        """Test that clear_pattern returns 0 when cache is disabled."""
        cache = cache_manager_disabled

        result = cache.clear_pattern("llm:unified:*")

        assert result == 0

    def test_clear_pattern_success(self, cache_manager_enabled, mock_redis):
        """Test clearing keys matching a pattern."""
        cache = cache_manager_enabled

        # Mock scan_iter to return matching keys
        matching_keys = [
            "llm:unified:groq:abc123",
            "llm:unified:groq:def456",
            "llm:unified:deepseek:xyz789",
        ]
        mock_redis.scan_iter.return_value = iter(matching_keys)

        result = cache.clear_pattern("llm:unified:groq:*")

        # Should have tried to delete keys
        assert result > 0
        assert mock_redis.delete.call_count > 0

    def test_clear_pattern_no_matches(self, cache_manager_enabled, mock_redis):
        """Test clearing pattern with no matches."""
        cache = cache_manager_enabled

        # Mock scan_iter to return empty
        mock_redis.scan_iter.return_value = iter([])

        result = cache.clear_pattern("llm:unified:nonexistent:*")

        assert result == 0

    def test_get_stats_cache_disabled(self, cache_manager_disabled):
        """Test get_stats when cache is disabled."""
        cache = cache_manager_disabled

        stats = cache.get_stats()

        assert stats["enabled"] is False
        assert stats["connected"] is False
        assert stats["total_keys"] == 0
        assert stats["unified_keys"] == 0

    def test_get_stats_cache_enabled(self, cache_manager_enabled, mock_redis):
        """Test get_stats when cache is enabled."""
        cache = cache_manager_enabled

        # Mock Redis info responses
        mock_redis.info.side_effect = lambda section: {
            "stats": {"db0": {"keys": 100}},
            "memory": {"used_memory": 1024000},
        }.get(section, {})

        # Mock scan_iter for unified keys count
        mock_redis.scan_iter.return_value = iter(["key1", "key2", "key3"])

        stats = cache.get_stats()

        assert stats["enabled"] is True
        assert stats["connected"] is True
        assert stats["ttl_seconds"] == 60
        # Note: total_keys may not match exactly due to mock structure

    def test_healthcheck_cache_disabled(self, cache_manager_disabled):
        """Test healthcheck when cache is disabled."""
        cache = cache_manager_disabled

        health = cache.healthcheck()

        assert health["status"] == "disabled"
        assert health["enabled"] is False
        assert health["connected"] is False
        assert health["latency_ms"] is None

    def test_healthcheck_cache_healthy(self, cache_manager_enabled, mock_redis):
        """Test healthcheck when cache is healthy."""
        cache = cache_manager_enabled

        # Mock ping to succeed
        mock_redis.ping.return_value = True

        health = cache.healthcheck()

        assert health["status"] == "healthy"
        assert health["enabled"] is True
        assert health["connected"] is True
        assert health["latency_ms"] is not None
        assert isinstance(health["latency_ms"], (int, float))

    def test_healthcheck_cache_unhealthy(self, cache_manager_enabled, mock_redis):
        """Test healthcheck when Redis is down."""
        cache = cache_manager_enabled

        # Mock ping to fail
        mock_redis.ping.side_effect = redis.RedisError("Connection failed")

        health = cache.healthcheck()

        assert health["status"] == "unhealthy"
        assert health["connected"] is False

    def test_cache_manager_repr(self, cache_manager_enabled, cache_manager_disabled):
        """Test string representation of cache manager."""
        repr_enabled = repr(cache_manager_enabled)
        assert "CacheManager" in repr_enabled
        assert "enabled" in repr_enabled

        repr_disabled = repr(cache_manager_disabled)
        assert "CacheManager" in repr_disabled
        assert "disabled" in repr_disabled


# ============================================================================
# CACHE KEY GENERATION TESTS
# ============================================================================


class TestCacheKeyGeneration:
    """Test suite specifically for cache key generation logic."""

    @pytest.fixture
    def cache(self, monkeypatch, mock_redis):
        """Create cache manager for testing."""
        monkeypatch.setenv("ENABLE_CACHE", "true")
        with patch("app.cache.redis.from_url", return_value=mock_redis):
            return CacheManager()

    def test_key_includes_provider(self, cache):
        """Test that cache key includes provider name."""
        key = cache.generate_key("groq", {"model": "test"})
        assert "groq" in key

    def test_key_includes_model(self, cache):
        """Test that different models produce different keys."""
        key1 = cache.generate_key("groq", {"model": "model-1"})
        key2 = cache.generate_key("groq", {"model": "model-2"})
        assert key1 != key2

    def test_key_includes_messages(self, cache):
        """Test that different messages produce different keys."""
        key1 = cache.generate_key(
            "groq", {"model": "test", "messages": [{"role": "user", "content": "A"}]}
        )
        key2 = cache.generate_key(
            "groq", {"model": "test", "messages": [{"role": "user", "content": "B"}]}
        )
        assert key1 != key2

    def test_key_includes_temperature(self, cache):
        """Test that different temperatures produce different keys."""
        key1 = cache.generate_key("groq", {"model": "test", "temperature": 0.5})
        key2 = cache.generate_key("groq", {"model": "test", "temperature": 0.9})
        assert key1 != key2

    def test_key_order_independent(self, cache):
        """Test that parameter order doesn't affect key."""
        key1 = cache.generate_key(
            "groq", {"model": "test", "temperature": 0.7, "max_tokens": 100}
        )
        key2 = cache.generate_key(
            "groq", {"max_tokens": 100, "model": "test", "temperature": 0.7}
        )
        # Keys should be identical (sorted JSON)
        assert key1 == key2

    def test_key_with_none_values(self, cache):
        """Test key generation with None values."""
        key = cache.generate_key(
            "groq", {"model": "test", "max_tokens": None, "temperature": 0.7}
        )
        assert isinstance(key, str)
        assert key.startswith("llm:unified:groq:")

    def test_key_format_structure(self, cache):
        """Test that key follows expected format."""
        key = cache.generate_key("groq", {"model": "test"})

        parts = key.split(":")
        assert len(parts) == 4
        assert parts[0] == "llm"
        assert parts[1] == "unified"
        assert parts[2] == "groq"
        assert len(parts[3]) == 16  # Hash length


# ============================================================================
# INTEGRATION TESTS
# ============================================================================


class TestCacheIntegration:
    """Integration tests for cache operations."""

    @pytest.fixture
    def cache(self, monkeypatch, mock_redis):
        """Create cache manager for integration testing."""
        monkeypatch.setenv("ENABLE_CACHE", "true")
        monkeypatch.setenv("CACHE_TTL_SECONDS", "300")
        with patch("app.cache.redis.from_url", return_value=mock_redis):
            return CacheManager()

    def test_cache_round_trip(self, cache, mock_redis):
        """Test complete cache workflow: generate key, set, get."""
        # Generate key
        request_data = {
            "model": "llama-3.3-70b-versatile",
            "messages": [{"role": "user", "content": "Hello"}],
            "temperature": 0.7,
        }
        key = cache.generate_key("groq", request_data)

        # Store data
        data = {
            "id": "chat-123",
            "model": "llama-3.3-70b-versatile",
            "choices": [{"message": {"role": "assistant", "content": "Hi!"}}],
        }
        success = cache.set(key, data)
        assert success is True

        # Retrieve data
        cached = cache.get(key)
        assert cached is not None
        assert cached["id"] == "chat-123"

    def test_cache_with_provider_response(self, cache):
        """Test caching a realistic provider response."""
        from app.core import ChatCompletionResponse, Choice, Message, Usage

        # Create realistic response
        response = ChatCompletionResponse(
            id="chatcmpl-123",
            object="chat.completion",
            created=1234567890,
            model="llama-3.3-70b-versatile",
            choices=[
                Choice(
                    index=0,
                    message=Message(role="assistant", content="Hello, how can I help?"),
                    finish_reason="stop",
                )
            ],
            usage=Usage(prompt_tokens=15, completion_tokens=8, total_tokens=23),
            provider="groq",
        )

        # Generate key
        request_data = {
            "model": "llama-3.3-70b-versatile",
            "messages": [{"role": "user", "content": "Hello"}],
        }
        key = cache.generate_key("groq", request_data)

        # Cache response
        success = cache.set(key, response.dict())
        assert success is True

        # Retrieve and verify
        cached = cache.get(key)
        assert cached is not None
        assert cached["id"] == "chatcmpl-123"
        assert cached["provider"] == "groq"
        assert cached["usage"]["total_tokens"] == 23
