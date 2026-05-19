# Redis Cache Migration Plan

## Overview

This document describes the strategy for migrating Redis cache keys from the current architecture (4 separate provider services) to the unified provider architecture.

## Current State

### Cache Key Structure (Per Provider)

Each provider service currently uses its own cache key format:

```
# Groq Service (DB 0)
groq:chat:{hash}

# DeepSeek Service (DB 0)
deepseek:chat:{hash}

# Gemini Service (DB 0)
gemini:chat:{hash}

# Anthropic Service (DB 0)
anthropic:chat:{hash}
```

### Cache Key Generation

Each service generates cache keys using:
```python
cache_data = {
    "model": request.model,
    "messages": [{"role": m.role, "content": m.content} for m in request.messages],
    "temperature": request.temperature,
    "max_tokens": request.max_tokens,
    "top_p": request.top_p,
}
cache_str = json.dumps(cache_data, sort_keys=True)
cache_hash = hashlib.sha256(cache_str.encode()).hexdigest()[:16]
cache_key = f"{provider}:chat:{cache_hash}"
```

## Target State

### Unified Cache Key Structure

The unified provider will use a consistent cache key format:

```
llm:unified:{provider}:{hash}
```

Examples:
```
llm:unified:groq:abc123...
llm:unified:deepseek:def456...
llm:unified:gemini:ghi789...
llm:unified:anthropic:jkl012...
```

### Benefits

1. **Clear namespacing**: `llm:unified:` prefix identifies unified provider cache
2. **Provider isolation**: Each provider has separate cache space
3. **Easy monitoring**: Can query all unified cache keys with pattern `llm:unified:*`
4. **Gradual migration**: Old and new cache can coexist

## Migration Strategy

### Option 1: No Migration (Recommended)

**Approach:** Start fresh with new cache keys, let old cache expire naturally.

**Pros:**
-  Simple and safe
-  No data migration complexity
-  Old cache expires automatically (TTL: 300s = 5 minutes)
-  No risk of cache corruption
-  Clean separation between old and new

**Cons:**
-  Cache miss for ~5 minutes during transition
-  Slight performance impact initially

**Implementation:**
```python
# Old cache keys continue to exist
# New cache keys start being created
# After 5 minutes (TTL), old cache expires

# No code changes needed!
```

**Recommendation:** Use this approach unless cache performance is critical during the 5-minute transition.

### Option 2: Dual Read (Backward Compatible)

**Approach:** Try new cache key first, fallback to old cache key if miss.

**Pros:**
-  No cache misses during transition
-  Gradual migration
-  Zero downtime

**Cons:**
-  More complex code
-  Slightly slower (two Redis queries on miss)
-  Temporary code that must be removed later

**Implementation:**

```python
# cache.py

class CacheManager:
    def get(self, provider: str, request_data: Dict[str, Any]) -> Optional[Dict]:
        """Get cached response with backward compatibility."""

        # Generate new cache key
        new_key = self.generate_new_key(provider, request_data)

        # Try new cache first
        cached = self.redis_client.get(new_key)
        if cached:
            logger.debug(f"Cache HIT (new): {new_key}")
            return json.loads(cached)

        # BACKWARD COMPATIBILITY: Try old cache key
        old_key = self.generate_old_key(provider, request_data)
        cached = self.redis_client.get(old_key)
        if cached:
            logger.info(f"Cache HIT (old): {old_key} - migrating to new key")
            # Optionally: Copy to new key
            self.redis_client.setex(new_key, self.ttl_seconds, cached)
            return json.loads(cached)

        logger.debug(f"Cache MISS: {new_key}")
        return None

    def generate_new_key(self, provider: str, request_data: Dict) -> str:
        """Generate unified cache key."""
        cache_str = json.dumps(request_data, sort_keys=True)
        cache_hash = hashlib.sha256(cache_str.encode()).hexdigest()[:16]
        return f"llm:unified:{provider}:{cache_hash}"

    def generate_old_key(self, provider: str, request_data: Dict) -> str:
        """Generate old-style cache key (for backward compatibility)."""
        cache_str = json.dumps(request_data, sort_keys=True)
        cache_hash = hashlib.sha256(cache_str.encode()).hexdigest()[:16]
        return f"{provider}:chat:{cache_hash}"
```

**Removal Plan:**
After 1 week (when all old cache has expired), remove the backward compatibility code:
```python
# Remove generate_old_key() method
# Remove old cache key fallback in get() method
```

### Option 3: Bulk Migration Script

**Approach:** Migrate all existing cache keys to new format.

**Pros:**
-  Immediate benefit of cache
-  Clean implementation

**Cons:**
-  Complex migration script
-  Risk of downtime during migration
-  Need to handle concurrent writes
-  Overkill for 5-minute TTL cache

**Implementation:**
```bash
# migration_script.py

import redis

r = redis.from_url("redis://redis:6379/0")

# Get all old cache keys
providers = ["groq", "deepseek", "gemini", "anthropic"]

for provider in providers:
    pattern = f"{provider}:chat:*"

    for key in r.scan_iter(match=pattern):
        # Get value
        value = r.get(key)
        if not value:
            continue

        # Get TTL
        ttl = r.ttl(key)
        if ttl < 0:
            ttl = 300  # Default TTL

        # Extract hash from old key
        hash_part = key.split(":")[-1]

        # Create new key
        new_key = f"llm:unified:{provider}:{hash_part}"

        # Copy to new key with same TTL
        r.setex(new_key, ttl, value)

        print(f"Migrated: {key} -> {new_key} (TTL: {ttl}s)")

print("Migration complete!")
```

**Recommendation:** NOT recommended due to complexity and short cache TTL.

## Recommended Approach

**Use Option 1: No Migration**

**Reasoning:**
1. Cache TTL is only 5 minutes
2. Old cache expires naturally
3. Simplest and safest approach
4. No code complexity
5. Performance impact is minimal (5 minutes of cache misses)

## Implementation Steps

### Step 1: Implement CacheManager (Unified Provider)

```python
# unified-provider/app/cache.py

import redis
import json
import hashlib
import logging
from typing import Optional, Dict, Any
import os

logger = logging.getLogger(__name__)

class CacheManager:
    """Shared cache manager for all providers."""

    def __init__(self):
        self.redis_client = None
        self.enabled = os.getenv("ENABLE_CACHE", "true").lower() == "true"
        self.ttl_seconds = int(os.getenv("CACHE_TTL_SECONDS", "300"))

        if self.enabled:
            self._connect()

    def _connect(self):
        """Connect to Redis."""
        redis_url = os.getenv("REDIS_URL", "redis://redis:6379/0")
        try:
            self.redis_client = redis.from_url(redis_url, decode_responses=True)
            self.redis_client.ping()
            logger.info(" Redis cache connected")
        except Exception as e:
            logger.warning(f" Redis connection failed (cache disabled): {e}")
            self.redis_client = None

    def generate_key(self, provider: str, request_data: Dict[str, Any]) -> str:
        """Generate unified cache key.

        Format: llm:unified:{provider}:{hash}
        """
        cache_str = json.dumps({
            "provider": provider,
            **request_data
        }, sort_keys=True)
        cache_hash = hashlib.sha256(cache_str.encode()).hexdigest()[:16]
        return f"llm:unified:{provider}:{cache_hash}"

    def get(self, key: str) -> Optional[Dict[str, Any]]:
        """Get value from cache."""
        if not self.enabled or not self.redis_client:
            return None

        try:
            cached = self.redis_client.get(key)
            if cached:
                logger.info(f" Cache HIT: {key}")
                return json.loads(cached)
            logger.debug(f"Cache MISS: {key}")
        except Exception as e:
            logger.warning(f"Cache read error: {e}")

        return None

    def set(self, key: str, value: Dict[str, Any]) -> None:
        """Set value in cache."""
        if not self.enabled or not self.redis_client:
            return

        try:
            self.redis_client.setex(key, self.ttl_seconds, json.dumps(value))
            logger.debug(f" Cached: {key}")
        except Exception as e:
            logger.warning(f"Cache write error: {e}")

    def delete(self, key: str) -> None:
        """Delete key from cache."""
        if not self.enabled or not self.redis_client:
            return

        try:
            self.redis_client.delete(key)
            logger.debug(f"Deleted cache key: {key}")
        except Exception as e:
            logger.warning(f"Cache delete error: {e}")

    def clear_pattern(self, pattern: str) -> int:
        """Clear all keys matching a pattern.

        Example: clear_pattern("llm:unified:groq:*")
        """
        if not self.enabled or not self.redis_client:
            return 0

        count = 0
        try:
            for key in self.redis_client.scan_iter(match=pattern):
                self.redis_client.delete(key)
                count += 1
            logger.info(f"Cleared {count} keys matching: {pattern}")
        except Exception as e:
            logger.error(f"Cache clear error: {e}")

        return count

# Singleton
cache_manager = CacheManager()
```

### Step 2: Deployment Plan

1. **Phase 1: Deploy unified provider** (Día 16)
   - New cache keys start being created
   - Old cache keys continue to exist
   - No impact on old services

2. **Phase 2: Migrate traffic 10%** (Día 17 morning)
   - 10% of requests use new cache
   - 90% still use old cache
   - Monitor cache hit rate

3. **Phase 3: Migrate traffic 50%** (Día 17 afternoon)
   - 50% new cache, 50% old cache
   - Cache hit rate should stabilize

4. **Phase 4: Migrate traffic 100%** (Día 18)
   - 100% of requests use new cache
   - Old cache keys stop being created
   - Old cache expires after 5 minutes

5. **Phase 5: Cleanup** (Día 19)
   - Optional: Delete all old cache keys
   - Monitor new cache performance

### Step 3: Monitoring

**Metrics to track:**

```python
# Add Prometheus metrics in cache.py

from prometheus_client import Counter, Histogram

cache_hits = Counter(
    "llm_cache_hits_total",
    "Total cache hits",
    ["provider"]
)

cache_misses = Counter(
    "llm_cache_misses_total",
    "Total cache misses",
    ["provider"]
)

cache_operation_duration = Histogram(
    "llm_cache_operation_duration_seconds",
    "Cache operation duration",
    ["operation"]  # get, set, delete
)
```

**Grafana dashboard queries:**
```promql
# Cache hit rate
rate(llm_cache_hits_total[5m]) / (
  rate(llm_cache_hits_total[5m]) +
  rate(llm_cache_misses_total[5m])
)

# Cache operations per second
rate(llm_cache_hits_total[5m])

# Cache operation latency
histogram_quantile(0.99, llm_cache_operation_duration_seconds)
```

## Rollback Plan

If issues arise:

```bash
# 1. Stop creating new cache keys
USE_UNIFIED_PROVIDER=false

# 2. Restart gateway
docker compose restart llm-gateway

# 3. Old cache still works
# Unified provider cache can be cleared if needed:
redis-cli DEL llm:unified:*
```

## Cache Key Examples

### Before (Current)

```
groq:chat:a1b2c3d4e5f6...
deepseek:chat:f1e2d3c4b5a6...
gemini:chat:1a2b3c4d5e6f...
anthropic:chat:6f5e4d3c2b1a...
```

### After (Unified)

```
llm:unified:groq:a1b2c3d4e5f6...
llm:unified:deepseek:f1e2d3c4b5a6...
llm:unified:gemini:1a2b3c4d5e6f...
llm:unified:anthropic:6f5e4d3c2b1a...
```

## Summary

 **Recommended:** Option 1 (No Migration)
- Let old cache expire naturally (5 minutes)
- Start fresh with new cache keys
- Simple, safe, and effective

 **Optional:** Option 2 (Dual Read)
- Use only if cache performance is critical during transition
- Add backward compatibility layer
- Remove after 1 week

 **Not Recommended:** Option 3 (Bulk Migration)
- Too complex for short TTL cache
- Risk of errors during migration
- Unnecessary overhead
