"""Settings cache normalization optimization.

This module implements hash-based caching for normalized settings to
avoid recreating the normalized dictionary on every get_settings() call.

Pinned against commit: 8331a121ea795b099953206ffc6b663ba5080e04
(development branch HEAD as of 2026-03-27)

Performance impact:
- Avoids dictionary copy overhead on every settings access
- Cache invalidated only when source settings change
"""

import hashlib
import logging
import os
import time
from typing import Any, Dict, Optional
from dataclasses import dataclass, field

# Module logger
logger = logging.getLogger(__name__)


@dataclass
class SettingsCacheMetrics:
    """Metrics for settings cache performance monitoring."""

    cache_hits: int = 0
    cache_misses: int = 0
    cache_invalidations: int = 0
    hash_calculations: int = 0

    @property
    def hit_rate(self) -> float:
        """Calculate cache hit rate."""
        total = self.cache_hits + self.cache_misses
        return self.cache_hits / total if total > 0 else 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary."""
        return {
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "cache_invalidations": self.cache_invalidations,
            "hash_calculations": self.hash_calculations,
            "hit_rate": f"{self.hit_rate:.2%}",
        }


class SettingsCache:
    """Hash-based cache for normalized settings.

    Features:
    - Hash-based invalidation (source settings change detected)
    - Automatic cache clearing on settings update
    - Performance metrics

    Usage:
        cache = SettingsCache()
        normalized = cache.get_normalized(raw_settings, normalize_fn)
    """

    def __init__(self):
        """Initialize the settings cache."""
        self._cache: Optional[Dict[str, Any]] = None
        self._hash: Optional[str] = None
        self._metrics = SettingsCacheMetrics()

        logger.debug("SettingsCache initialized")

    def get_normalized(
        self, raw_settings: Dict[str, Any], normalize_fn: callable
    ) -> Dict[str, Any]:
        """Get normalized settings, using cache if available.

        Args:
            raw_settings: Raw settings dictionary
            normalize_fn: Function to normalize settings

        Returns:
            Normalized settings dictionary
        """
        # Calculate hash of raw settings
        current_hash = self._calculate_hash(raw_settings)
        self._metrics.hash_calculations += 1

        # Check if cache is valid
        if current_hash == self._hash and self._cache is not None:
            self._metrics.cache_hits += 1
            logger.debug("Settings cache hit")
            return self._cache

        # Cache miss or invalidation
        if self._cache is not None and current_hash != self._hash:
            # Settings changed - track invalidation
            self._metrics.cache_invalidations += 1
            logger.debug("Settings cache invalidated (hash changed)")

        self._metrics.cache_misses += 1
        logger.debug("Settings cache miss, normalizing")

        normalized = normalize_fn(raw_settings)

        # Update cache
        self._cache = normalized
        self._hash = current_hash

        return normalized

    def invalidate(self) -> None:
        """Invalidate the cache.

        Call this when settings are known to have changed.
        """
        if self._cache is not None:
            self._cache = None
            self._hash = None
            self._metrics.cache_invalidations += 1

            logger.info("Settings cache invalidated")

    def _calculate_hash(self, settings: Dict[str, Any]) -> str:
        """Calculate hash of settings dictionary.

        Args:
            settings: Settings dictionary

        Returns:
            MD5 hash string
        """
        # Use sorted items for consistent hashing
        content = str(sorted(settings.items()))
        return hashlib.md5(content.encode()).hexdigest()

    def get_metrics(self) -> Dict[str, Any]:
        """Get current metrics."""
        return {
            **self._metrics.to_dict(),
            "is_cached": self._cache is not None,
        }

    def clear(self) -> None:
        """Clear all cache state."""
        self._cache = None
        self._hash = None
        self._metrics = SettingsCacheMetrics()

        logger.debug("Settings cache cleared")


# Module-level cache instance
_settings_cache = SettingsCache()


def get_settings_cache() -> SettingsCache:
    """Get the module-level settings cache."""
    return _settings_cache


def get_cached_settings(
    raw_settings: Dict[str, Any], normalize_fn: callable
) -> Dict[str, Any]:
    """Get normalized settings with caching.

    Args:
        raw_settings: Raw settings dictionary
        normalize_fn: Function to normalize settings

    Returns:
        Normalized settings dictionary
    """
    return _settings_cache.get_normalized(raw_settings, normalize_fn)


def invalidate_settings_cache() -> None:
    """Invalidate the settings cache."""
    _settings_cache.invalidate()


def get_settings_cache_metrics() -> Dict[str, Any]:
    """Get settings cache metrics."""
    return _settings_cache.get_metrics()
