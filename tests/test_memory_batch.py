"""Comprehensive tests for memory batch save functionality.

Tests cover:
- Operation count threshold
- Time window threshold
- Force save
- Metrics tracking
- Edge cases
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

"""

import time
import pytest
from unittest.mock import patch


class TestMemoryBatchSaver:
    """Test suite for MemoryBatchSaver class."""

    def setup_method(self):
        """Create fresh saver for each test."""
        from python.helpers.memory_batch import MemoryBatchSaver

        self.saver = MemoryBatchSaver(threshold=5, time_window=0.5)

    # =========================================================================
    # Operation Count Threshold Tests
    # =========================================================================

    def test_save_after_threshold(self):
        """Verify save triggers after threshold operations."""
        for i in range(4):
            self.saver.mark_dirty()
            assert not self.saver.maybe_save()

        self.saver.mark_dirty()
        assert self.saver.maybe_save()

    def test_save_resets_operation_count(self):
        """Verify operation count resets after save."""
        for i in range(5):
            self.saver.mark_dirty()

        self.saver.maybe_save()
        self.saver.on_save_completed()

        assert self.saver.operation_count == 0

    def test_save_resets_dirty_flag(self):
        """Verify dirty flag resets after save."""
        for i in range(5):
            self.saver.mark_dirty()

        self.saver.maybe_save()
        self.saver.on_save_completed()

        assert not self.saver.is_dirty

    # =========================================================================
    # Time Window Threshold Tests
    # =========================================================================

    def test_save_after_time_window(self):
        """Verify save triggers after time window."""
        self.saver.mark_dirty()
        assert not self.saver.maybe_save()

        time.sleep(0.6)

        assert self.saver.maybe_save()

    def test_save_by_count_before_time(self):
        """Verify save by count happens before time window."""
        for i in range(5):
            self.saver.mark_dirty()

        # Should trigger by count, not time
        assert self.saver.maybe_save()

    # =========================================================================
    # Force Save Tests
    # =========================================================================

    def test_force_save_when_dirty(self):
        """Verify force save returns True when dirty."""
        self.saver.mark_dirty()
        assert self.saver.force_save()

    def test_force_save_when_not_dirty(self):
        """Verify force save returns False when not dirty."""
        assert not self.saver.force_save()

    def test_force_save_increments_metric(self):
        """Verify force save increments metric."""
        self.saver.mark_dirty()
        self.saver.force_save()

        metrics = self.saver.get_metrics()
        assert metrics["force_saves"] == 1

    # =========================================================================
    # Metrics Tests
    # =========================================================================

    def test_metrics_track_operations(self):
        """Verify metrics track operations."""
        for i in range(10):
            self.saver.mark_dirty()

        metrics = self.saver.get_metrics()
        assert metrics["operations"] == 10

    def test_metrics_track_saves(self):
        """Verify metrics track saves."""
        for i in range(5):
            self.saver.mark_dirty()
        self.saver.maybe_save()
        self.saver.on_save_completed()

        for i in range(5):
            self.saver.mark_dirty()
        self.saver.maybe_save()
        self.saver.on_save_completed()

        metrics = self.saver.get_metrics()
        assert metrics["saves"] == 2

    def test_metrics_calculate_batch_ratio(self):
        """Verify metrics calculate batch ratio."""
        for i in range(10):
            self.saver.mark_dirty()
        self.saver.maybe_save()
        self.saver.on_save_completed()

        metrics = self.saver.get_metrics()
        assert metrics["batch_ratio"] == "10.0"

    # =========================================================================
    # Edge Case Tests
    # =========================================================================

    def test_no_save_when_clean(self):
        """Verify no save when not dirty."""
        assert not self.saver.maybe_save()

    def test_threshold_one(self):
        """Verify threshold of 1 saves immediately."""
        from python.helpers.memory_batch import MemoryBatchSaver

        saver = MemoryBatchSaver(threshold=1)

        saver.mark_dirty()
        assert saver.maybe_save()

    def test_very_long_time_window(self):
        """Verify long time window doesn't cause issues."""
        from python.helpers.memory_batch import MemoryBatchSaver

        saver = MemoryBatchSaver(threshold=100, time_window=3600)

        saver.mark_dirty()
        assert not saver.maybe_save()

    # =========================================================================
    # State Tests
    # =========================================================================

    def test_is_dirty_after_mark(self):
        """Verify is_dirty is True after mark_dirty."""
        self.saver.mark_dirty()
        assert self.saver.is_dirty

    def test_operation_count_after_marks(self):
        """Verify operation count tracks marks."""
        for i in range(3):
            self.saver.mark_dirty()

        assert self.saver.operation_count == 3

    def test_time_since_last_save(self):
        """Verify time_since_last_save is measured."""
        time.sleep(0.1)
        elapsed = self.saver.time_since_last_save
        assert elapsed >= 0.1

    def test_max_data_loss_operations(self):
        """Verify max_data_loss_operations calculation."""
        assert self.saver.max_data_loss_operations == 4

    def test_max_data_loss_time(self):
        """Verify max_data_loss_time calculation."""
        assert self.saver.max_data_loss_time == 0.5

    # =========================================================================
    # Reset Tests
    # =========================================================================

    def test_reset_clears_state(self):
        """Verify reset clears all state."""
        for i in range(10):
            self.saver.mark_dirty()

        self.saver.reset()

        assert not self.saver.is_dirty
        assert self.saver.operation_count == 0

    def test_reset_clears_metrics(self):
        """Verify reset clears metrics."""
        for i in range(10):
            self.saver.mark_dirty()
        self.saver.maybe_save()
        self.saver.on_save_completed()

        self.saver.reset()

        metrics = self.saver.get_metrics()
        assert metrics["operations"] == 0
        assert metrics["saves"] == 0


class TestModuleLevelFunctions:
    """Test suite for module-level convenience functions."""

    def test_get_batch_saver(self):
        """Verify get_batch_saver returns instance."""
        from python.helpers.memory_batch import get_batch_saver

        saver = get_batch_saver()
        assert saver is not None

    def test_mark_dirty(self):
        """Verify mark_dirty function works."""
        from python.helpers.memory_batch import mark_dirty, get_batch_saver

        saver = get_batch_saver()
        initial_count = saver.operation_count

        mark_dirty()

        assert saver.operation_count == initial_count + 1

    def test_maybe_save(self):
        """Verify maybe_save function works."""
        from python.helpers.memory_batch import maybe_save, get_batch_saver

        saver = get_batch_saver()
        # Reset to clean state
        saver.reset()

        assert not maybe_save()

    def test_force_save(self):
        """Verify force_save function works."""
        from python.helpers.memory_batch import force_save, mark_dirty

        mark_dirty()
        assert force_save()

    def test_get_batch_save_metrics(self):
        """Verify get_batch_save_metrics returns dict."""
        from python.helpers.memory_batch import get_batch_save_metrics

        metrics = get_batch_save_metrics()
        assert isinstance(metrics, dict)
        assert "operations" in metrics


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
