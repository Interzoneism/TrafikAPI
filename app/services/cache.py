"""Simple in-memory caching service with TTL and LRU eviction support."""

import hashlib
import json
import logging
from collections import OrderedDict
from datetime import datetime, timedelta
from typing import Any, Optional

logger = logging.getLogger(__name__)

# Default maximum cache size
DEFAULT_MAX_SIZE = 10000


class CacheEntry:
    """A cache entry with expiration."""
    
    def __init__(self, value: Any, ttl_seconds: int):
        self.value = value
        self.expires_at = datetime.now() + timedelta(seconds=ttl_seconds)
        self.last_accessed = datetime.now()
    
    def is_expired(self) -> bool:
        return datetime.now() > self.expires_at
    
    def touch(self) -> None:
        """Update last accessed time."""
        self.last_accessed = datetime.now()


class CacheService:
    """In-memory cache with TTL support and LRU eviction."""
    
    def __init__(self, max_size: int = DEFAULT_MAX_SIZE):
        self._cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self._max_size = max_size
        self._stats = {"hits": 0, "misses": 0, "evictions": 0}
    
    def _make_key(self, prefix: str, data: Any) -> str:
        """Create a cache key from prefix and data."""
        serialized = json.dumps(data, sort_keys=True, default=str)
        hash_val = hashlib.md5(serialized.encode()).hexdigest()[:16]
        return f"{prefix}:{hash_val}"
    
    def get(self, prefix: str, data: Any) -> Optional[Any]:
        """Get a cached value if it exists and is not expired."""
        key = self._make_key(prefix, data)
        entry = self._cache.get(key)
        
        if entry is None:
            self._stats["misses"] += 1
            return None
        
        if entry.is_expired():
            del self._cache[key]
            self._stats["misses"] += 1
            logger.debug(f"Cache expired: {prefix}")
            return None
        
        # Move to end for LRU tracking and update access time
        self._cache.move_to_end(key)
        entry.touch()
        
        self._stats["hits"] += 1
        logger.debug(f"Cache hit: {prefix}")
        return entry.value
    
    def set(self, prefix: str, data: Any, value: Any, ttl_seconds: int) -> None:
        """Store a value in the cache with TTL."""
        key = self._make_key(prefix, data)
        
        # If key exists, move to end
        if key in self._cache:
            self._cache.move_to_end(key)
        
        self._cache[key] = CacheEntry(value, ttl_seconds)
        
        # Evict oldest entries if over max size
        while len(self._cache) > self._max_size:
            self._evict_oldest()
        
        logger.debug(f"Cache set: {prefix} (TTL: {ttl_seconds}s, size: {len(self._cache)})")
    
    def _evict_oldest(self) -> None:
        """Evict the oldest (least recently used) entry."""
        if self._cache:
            oldest_key = next(iter(self._cache))
            del self._cache[oldest_key]
            self._stats["evictions"] += 1
            logger.debug(f"Cache evicted oldest entry")
    
    def clear(self) -> None:
        """Clear all cached entries."""
        self._cache.clear()
        logger.info("Cache cleared")
    
    def cleanup_expired(self) -> int:
        """Remove expired entries and return count removed."""
        expired_keys = [
            key for key, entry in self._cache.items() 
            if entry.is_expired()
        ]
        for key in expired_keys:
            del self._cache[key]
        return len(expired_keys)
    
    def get_stats(self) -> dict:
        """Get cache statistics."""
        return {
            **self._stats,
            "size": len(self._cache),
            "max_size": self._max_size,
            "hit_rate": (
                self._stats["hits"] / (self._stats["hits"] + self._stats["misses"])
                if (self._stats["hits"] + self._stats["misses"]) > 0
                else 0
            ),
        }


# Global cache instance
cache = CacheService()
