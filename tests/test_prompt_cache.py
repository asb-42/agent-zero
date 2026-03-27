"""Comprehensive tests for prompt file caching.

Tests cover:
- Cache hit/miss behavior
- mtime-based invalidation
- Cache size limits and eviction
- Error handling (file not found, permission denied, encoding errors)
- Graceful degradation
- Metrics tracking
- Edge cases
"""

import os
import sys
import tempfile
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from unittest.mock import patch, MagicMock

import pytest


class TestPromptFileCache:
    """Test suite for PromptFileCache class."""

    def setup_method(self):
        """Create fresh cache for each test."""
        from python.helpers.prompt_cache import PromptFileCache

        self.cache = PromptFileCache(max_size=5)

    def teardown_method(self):
        """Clean up after each test."""
        self.cache.clear()

    # =========================================================================
    # Happy Path Tests
    # =========================================================================

    def test_cache_hit_returns_same_content(self, tmp_path):
        """Verify cache returns identical content on second read."""
        filepath = tmp_path / "test.md"
        filepath.write_text("# Test Content\nLine 2")

        result1 = self.cache.get_cached_content(str(filepath))
        result2 = self.cache.get_cached_content(str(filepath))

        assert result1 == result2
        assert result1 == "# Test Content\nLine 2"

    def test_cache_hit_increments_metric(self, tmp_path):
        """Verify cache hit increments hits metric."""
        filepath = tmp_path / "test.md"
        filepath.write_text("content")

        self.cache.get_cached_content(str(filepath))  # miss
        self.cache.get_cached_content(str(filepath))  # hit

        metrics = self.cache.get_metrics()
        assert metrics["hits"] == 1
        assert metrics["misses"] == 1

    def test_cache_miss_increments_metric(self, tmp_path):
        """Verify cache miss increments misses metric."""
        filepath = tmp_path / "test.md"
        filepath.write_text("content")

        self.cache.get_cached_content(str(filepath))

        metrics = self.cache.get_metrics()
        assert metrics["misses"] == 1
        assert metrics["hits"] == 0

    # =========================================================================
    # Cache Invalidation Tests
    # =========================================================================

    def test_invalidation_on_file_change(self, tmp_path):
        """Verify cache is invalidated when file is modified."""
        filepath = tmp_path / "test.md"
        filepath.write_text("Original")

        result1 = self.cache.get_cached_content(str(filepath))
        assert "Original" in result1

        # Modify file (ensure mtime changes)
        time.sleep(0.1)
        filepath.write_text("Updated")

        result2 = self.cache.get_cached_content(str(filepath))
        assert "Updated" in result2
        assert "Original" not in result2

    def test_invalidation_increments_metric(self, tmp_path):
        """Verify invalidation increments invalidations metric."""
        filepath = tmp_path / "test.md"
        filepath.write_text("Original")

        self.cache.get_cached_content(str(filepath))

        time.sleep(0.1)
        filepath.write_text("Updated")

        self.cache.get_cached_content(str(filepath))

        metrics = self.cache.get_metrics()
        assert metrics["invalidations"] == 1

    def test_no_invalidation_without_change(self, tmp_path):
        """Verify no invalidation when file unchanged."""
        filepath = tmp_path / "test.md"
        filepath.write_text("content")

        self.cache.get_cached_content(str(filepath))
        self.cache.get_cached_content(str(filepath))

        metrics = self.cache.get_metrics()
        assert metrics["invalidations"] == 0

    # =========================================================================
    # Cache Size Limit Tests
    # =========================================================================

    def test_cache_respects_size_limit(self, tmp_path):
        """Verify cache doesn't exceed max size."""
        for i in range(10):
            filepath = tmp_path / f"file_{i}.md"
            filepath.write_text(f"Content {i}")
            self.cache.get_cached_content(str(filepath))

        assert self.cache.size <= self.cache._max_size

    def test_eviction_removes_oldest(self, tmp_path):
        """Verify oldest entries are evicted first."""
        from python.helpers.prompt_cache import PromptFileCache

        cache = PromptFileCache(max_size=3)

        files = []
        for i in range(4):
            filepath = tmp_path / f"file_{i}.md"
            filepath.write_text(f"Content {i}")
            files.append(str(filepath))
            cache.get_cached_content(str(filepath))
            time.sleep(0.01)  # Ensure different mtimes

        # First file should be evicted
        assert files[0] not in cache._cache
        assert files[3] in cache._cache

    # =========================================================================
    # Error Handling Tests
    # =========================================================================

    def test_file_not_found_raises_error(self):
        """Verify FileNotFoundError is raised for missing files."""
        with pytest.raises(FileNotFoundError):
            self.cache.get_cached_content("/nonexistent/path.md")

    def test_file_not_found_increments_error_metric(self):
        """Verify error metric is incremented on file not found."""
        with pytest.raises(FileNotFoundError):
            self.cache.get_cached_content("/nonexistent/path.md")

        metrics = self.cache.get_metrics()
        assert metrics["errors"] == 1

    @pytest.mark.skipif(
        os.getuid() == 0, reason="Permission test skipped when running as root"
    )
    def test_permission_error_handling(self, tmp_path):
        """Verify PermissionError is handled correctly."""
        filepath = tmp_path / "restricted.md"
        filepath.write_text("content")
        filepath.chmod(0o000)

        try:
            with pytest.raises(PermissionError):
                self.cache.get_cached_content(str(filepath))
        finally:
            # Restore permissions for cleanup
            filepath.chmod(0o644)

    def test_encoding_error_handling(self, tmp_path):
        """Verify encoding errors are handled correctly."""
        filepath = tmp_path / "binary.md"
        filepath.write_bytes(b"\x80\x81\x82")

        with pytest.raises(UnicodeDecodeError):
            self.cache.get_cached_content(str(filepath), encoding="utf-8")

    # =========================================================================
    # Edge Case Tests
    # =========================================================================

    def test_empty_file(self, tmp_path):
        """Verify empty files are cached correctly."""
        filepath = tmp_path / "empty.md"
        filepath.write_text("")

        result = self.cache.get_cached_content(str(filepath))
        assert result == ""

    def test_large_file(self, tmp_path):
        """Verify large files are cached correctly."""
        large_content = "x" * (1024 * 1024)  # 1MB
        filepath = tmp_path / "large.md"
        filepath.write_text(large_content)

        result = self.cache.get_cached_content(str(filepath))
        assert result == large_content

    def test_unicode_content(self, tmp_path):
        """Verify Unicode content is cached correctly."""
        filepath = tmp_path / "unicode.md"
        filepath.write_text("Hello 🌍 ñ ü ö 中文")

        result = self.cache.get_cached_content(str(filepath))
        assert "🌍" in result
        assert "中文" in result

    def test_special_characters(self, tmp_path):
        """Verify special characters are preserved."""
        filepath = tmp_path / "special.md"
        filepath.write_text("# Test\n\n- Item\n\n{{variable}}")

        result = self.cache.get_cached_content(str(filepath))
        assert "{{variable}}" in result

    # =========================================================================
    # Clear Cache Tests
    # =========================================================================

    def test_clear_removes_all_entries(self, tmp_path):
        """Verify clear removes all cache entries."""
        for i in range(5):
            filepath = tmp_path / f"file_{i}.md"
            filepath.write_text(f"Content {i}")
            self.cache.get_cached_content(str(filepath))

        assert self.cache.size == 5

        self.cache.clear()

        assert self.cache.size == 0

    def test_clear_resets_metrics(self, tmp_path):
        """Verify clear resets metrics."""
        filepath = tmp_path / "test.md"
        filepath.write_text("content")

        self.cache.get_cached_content(str(filepath))

        self.cache.clear()

        metrics = self.cache.get_metrics()
        assert metrics["hits"] == 0
        assert metrics["misses"] == 0

    # =========================================================================
    # Metrics Tests
    # =========================================================================

    def test_hit_rate_calculation(self, tmp_path):
        """Verify hit rate is calculated correctly."""
        filepath = tmp_path / "test.md"
        filepath.write_text("content")

        self.cache.get_cached_content(str(filepath))  # miss
        self.cache.get_cached_content(str(filepath))  # hit
        self.cache.get_cached_content(str(filepath))  # hit

        metrics = self.cache.get_metrics()
        assert metrics["hit_rate"] == "66.67%"

    def test_bytes_cached_tracking(self, tmp_path):
        """Verify bytes_cached tracks total cached size."""
        filepath = tmp_path / "test.md"
        content = "x" * 1000
        filepath.write_text(content)

        self.cache.get_cached_content(str(filepath))

        metrics = self.cache.get_metrics()
        assert metrics["bytes_cached"] == 1000


class TestPromptFileCacheIntegration:
    """Integration tests for prompt caching with Agent Zero."""

    def test_module_level_cache_exists(self):
        """Verify module-level cache is accessible."""
        from python.helpers.prompt_cache import get_prompt_file_cache

        cache = get_prompt_file_cache()
        assert cache is not None
        assert hasattr(cache, "get_cached_content")

    def test_clear_prompt_cache_function(self):
        """Verify clear_prompt_cache function works."""
        from python.helpers.prompt_cache import (
            clear_prompt_cache,
            get_prompt_file_cache,
        )

        cache = get_prompt_file_cache()
        # Cache might have entries from other tests
        clear_prompt_cache()
        assert cache.size == 0

    def test_get_cache_metrics_function(self):
        """Verify get_cache_metrics returns dict."""
        from python.helpers.prompt_cache import get_cache_metrics

        metrics = get_cache_metrics()
        assert isinstance(metrics, dict)
        assert "hits" in metrics
        assert "misses" in metrics


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
