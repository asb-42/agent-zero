"""Comprehensive tests for settings cache normalization.

Tests cover:
- Cache hit/miss behavior
- Hash-based invalidation
- Cache clearing
- Metrics tracking
- Edge cases
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

"""

import hashlib
import pytest
from unittest.mock import MagicMock, patch


class TestSettingsCache:
    """Test suite for SettingsCache class."""

    def setup_method(self):
        """Create fresh cache for each test."""
        from python.helpers.settings_cache import SettingsCache

        self.cache = SettingsCache()

        # Simple normalize function for testing
        self.normalize_fn = lambda s: {k.upper(): v for k, v in s.items()}

    # =========================================================================
    # Cache Hit/Miss Tests
    # =========================================================================

    def test_cache_hit_returns_same_object(self):
        """Verify cache hit returns same object reference."""
        settings = {"theme": "dark", "language": "en"}

        result1 = self.cache.get_normalized(settings, self.normalize_fn)
        result2 = self.cache.get_normalized(settings, self.normalize_fn)

        assert result1 is result2

    def test_cache_hit_increments_metric(self):
        """Verify cache hit increments hits metric."""
        settings = {"theme": "dark"}

        self.cache.get_normalized(settings, self.normalize_fn)  # miss
        self.cache.get_normalized(settings, self.normalize_fn)  # hit

        metrics = self.cache.get_metrics()
        assert metrics["cache_hits"] == 1
        assert metrics["cache_misses"] == 1

    def test_cache_miss_increments_metric(self):
        """Verify cache miss increments misses metric."""
        settings = {"theme": "dark"}

        self.cache.get_normalized(settings, self.normalize_fn)

        metrics = self.cache.get_metrics()
        assert metrics["cache_misses"] == 1

    # =========================================================================
    # Hash-Based Invalidation Tests
    # =========================================================================

    def test_invalidation_on_settings_change(self):
        """Verify cache is invalidated when settings change."""
        settings1 = {"theme": "dark"}
        settings2 = {"theme": "light"}

        result1 = self.cache.get_normalized(settings1, self.normalize_fn)
        result2 = self.cache.get_normalized(settings2, self.normalize_fn)

        assert result1 is not result2
        assert result1["THEME"] == "dark"
        assert result2["THEME"] == "light"

    def test_invalidation_increments_metric(self):
        """Verify invalidation increments metric."""
        settings1 = {"theme": "dark"}
        settings2 = {"theme": "light"}

        self.cache.get_normalized(settings1, self.normalize_fn)
        self.cache.get_normalized(settings2, self.normalize_fn)

        metrics = self.cache.get_metrics()
        assert metrics["cache_invalidations"] == 1

    def test_no_invalidation_without_change(self):
        """Verify no invalidation when settings unchanged."""
        settings = {"theme": "dark"}

        self.cache.get_normalized(settings, self.normalize_fn)
        self.cache.get_normalized(settings, self.normalize_fn)

        metrics = self.cache.get_metrics()
        assert metrics["cache_invalidations"] == 0

    # =========================================================================
    # Clear Cache Tests
    # =========================================================================

    def test_clear_removes_cache(self):
        """Verify clear removes cache."""
        settings = {"theme": "dark"}

        self.cache.get_normalized(settings, self.normalize_fn)
        assert self.cache._cache is not None

        self.cache.clear()
        assert self.cache._cache is None

    def test_clear_resets_metrics(self):
        """Verify clear resets metrics."""
        settings = {"theme": "dark"}

        self.cache.get_normalized(settings, self.normalize_fn)
        self.cache.clear()

        metrics = self.cache.get_metrics()
        assert metrics["cache_hits"] == 0
        assert metrics["cache_misses"] == 0

    # =========================================================================
    # Invalidate Tests
    # =========================================================================

    def test_invalidate_clears_cache(self):
        """Verify invalidate clears cache."""
        settings = {"theme": "dark"}

        self.cache.get_normalized(settings, self.normalize_fn)
        assert self.cache._cache is not None

        self.cache.invalidate()
        assert self.cache._cache is None

    def test_invalidate_idempotent(self):
        """Verify invalidate can be called multiple times."""
        # First populate the cache
        settings = {"theme": "dark"}
        self.cache.get_normalized(settings, self.normalize_fn)

        # Now invalidate multiple times
        self.cache.invalidate()
        self.cache.invalidate()
        self.cache.invalidate()

        metrics = self.cache.get_metrics()
        assert metrics["cache_invalidations"] == 1  # Only first call increments

    # =========================================================================
    # Hash Function Tests
    # =========================================================================

    def test_hash_consistent_for_same_settings(self):
        """Verify same settings produce same hash."""
        settings = {"theme": "dark", "language": "en"}

        hash1 = self.cache._calculate_hash(settings)
        hash2 = self.cache._calculate_hash(settings)

        assert hash1 == hash2

    def test_hash_changes_with_content(self):
        """Verify hash changes when settings change."""
        settings1 = {"theme": "dark"}
        settings2 = {"theme": "light"}

        hash1 = self.cache._calculate_hash(settings1)
        hash2 = self.cache._calculate_hash(settings2)

        assert hash1 != hash2

    def test_hash_ignores_key_order(self):
        """Verify hash is consistent regardless of key order."""
        settings1 = {"a": 1, "b": 2}
        settings2 = {"b": 2, "a": 1}

        hash1 = self.cache._calculate_hash(settings1)
        hash2 = self.cache._calculate_hash(settings2)

        assert hash1 == hash2

    # =========================================================================
    # Edge Case Tests
    # =========================================================================

    def test_empty_settings(self):
        """Verify empty settings are handled."""
        settings = {}

        result = self.cache.get_normalized(settings, self.normalize_fn)
        assert result == {}

    def test_nested_settings(self):
        """Verify nested settings are handled."""
        settings = {"theme": "dark", "model": {"provider": "openai"}}

        result = self.cache.get_normalized(settings, self.normalize_fn)
        assert "THEME" in result
        assert "MODEL" in result

    def test_large_settings(self):
        """Verify large settings are handled."""
        settings = {f"key_{i}": f"value_{i}" for i in range(100)}

        result = self.cache.get_normalized(settings, self.normalize_fn)
        assert len(result) == 100

    # =========================================================================
    # Metrics Tests
    # =========================================================================

    def test_hit_rate_calculation(self):
        """Verify hit rate is calculated correctly."""
        settings = {"theme": "dark"}

        self.cache.get_normalized(settings, self.normalize_fn)  # miss
        self.cache.get_normalized(settings, self.normalize_fn)  # hit
        self.cache.get_normalized(settings, self.normalize_fn)  # hit

        metrics = self.cache.get_metrics()
        assert metrics["hit_rate"] == "66.67%"

    def test_hash_calculations_tracked(self):
        """Verify hash calculations are tracked."""
        settings1 = {"theme": "dark"}
        settings2 = {"theme": "light"}

        self.cache.get_normalized(settings1, self.normalize_fn)
        self.cache.get_normalized(settings2, self.normalize_fn)

        metrics = self.cache.get_metrics()
        assert metrics["hash_calculations"] == 2


class TestModuleLevelFunctions:
    """Test suite for module-level convenience functions."""

    def test_get_settings_cache(self):
        """Verify get_settings_cache returns instance."""
        from python.helpers.settings_cache import get_settings_cache

        cache = get_settings_cache()
        assert cache is not None

    def test_get_cached_settings(self):
        """Verify get_cached_settings function works."""
        from python.helpers.settings_cache import get_cached_settings

        settings = {"theme": "dark"}
        normalize_fn = lambda s: {k.upper(): v for k, v in s.items()}

        result = get_cached_settings(settings, normalize_fn)
        assert "THEME" in result

    def test_invalidate_settings_cache(self):
        """Verify invalidate_settings_cache function works."""
        from python.helpers.settings_cache import (
            invalidate_settings_cache,
            get_settings_cache,
        )

        cache = get_settings_cache()
        cache.get_normalized({"theme": "dark"}, lambda s: s)

        invalidate_settings_cache()

        assert cache._cache is None

    def test_get_settings_cache_metrics(self):
        """Verify get_settings_cache_metrics returns dict."""
        from python.helpers.settings_cache import get_settings_cache_metrics

        metrics = get_settings_cache_metrics()
        assert isinstance(metrics, dict)
        assert "cache_hits" in metrics


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
