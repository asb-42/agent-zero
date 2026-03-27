"""Memory batch save optimization.

This module implements hybrid batch saving for memory operations to
reduce disk I/O. Saves occur after either:
- N operations accumulated, OR
- T seconds elapsed since last save

Pinned against commit: 8331a121ea795b099953206ffc6b663ba5080e04
(development branch HEAD as of 2026-03-27)

Performance impact:
- Reduces disk writes by ~90% (1 per operation → 1 per 10 operations)
- Maximum data loss window bounded by time and count thresholds
"""

import logging
import time
from typing import Any, Dict, Optional
from dataclasses import dataclass

# Module logger
logger = logging.getLogger(__name__)


@dataclass
class BatchSaveMetrics:
    """Metrics for batch save performance monitoring."""

    operations: int = 0
    saves: int = 0
    force_saves: int = 0
    bytes_written: int = 0

    @property
    def batch_ratio(self) -> float:
        """Calculate batch ratio (operations per save)."""
        return self.operations / self.saves if self.saves > 0 else 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary."""
        return {
            "operations": self.operations,
            "saves": self.saves,
            "force_saves": self.force_saves,
            "bytes_written": self.bytes_written,
            "batch_ratio": f"{self.batch_ratio:.1f}",
            "operations_per_save": f"{self.batch_ratio:.1f}",
        }


class MemoryBatchSaver:
    """Hybrid batch saver for memory operations.

    Features:
    - Operation count threshold (save after N operations)
    - Time window threshold (save after T seconds)
    - Force save for critical operations
    - Performance metrics

    Usage:
        saver = MemoryBatchSaver(threshold=10, time_window=30.0)
        saver.mark_dirty()  # After each operation
        saver.maybe_save()  # Check and save if threshold met
    """

    def __init__(self, threshold: int = 10, time_window: float = 30.0):
        """Initialize the batch saver.

        Args:
            threshold: Save after this many operations
            time_window: Save after this many seconds
        """
        self._threshold = threshold
        self._time_window = time_window
        self._dirty = False
        self._operation_count = 0
        self._last_save_time = time.time()
        self._metrics = BatchSaveMetrics()

        logger.debug(
            "MemoryBatchSaver initialized",
            extra={"threshold": threshold, "time_window": time_window},
        )

    def mark_dirty(self) -> None:
        """Mark that an operation has occurred.

        Call this after each memory operation (insert, delete, update).
        """
        self._dirty = True
        self._operation_count += 1
        self._metrics.operations += 1

        logger.debug("Marked dirty", extra={"operation_count": self._operation_count})

    def maybe_save(self) -> bool:
        """Check if save should occur and execute if threshold met.

        Returns:
            True if save was performed
        """
        if not self._dirty:
            return False

        now = time.time()
        time_elapsed = now - self._last_save_time

        should_save = (
            self._operation_count >= self._threshold
            or time_elapsed >= self._time_window
        )

        if should_save:
            logger.info(
                "Batch save triggered",
                extra={
                    "operations": self._operation_count,
                    "time_elapsed": f"{time_elapsed:.1f}s",
                    "reason": "count"
                    if self._operation_count >= self._threshold
                    else "time",
                },
            )
            return True

        logger.debug(
            "Batch save deferred",
            extra={
                "operations": self._operation_count,
                "threshold": self._threshold,
                "time_elapsed": f"{time_elapsed:.1f}s",
            },
        )
        return False

    def on_save_completed(self, bytes_written: int = 0) -> None:
        """Call after a save operation completes.

        Args:
            bytes_written: Number of bytes written (for metrics)
        """
        self._dirty = False
        self._operation_count = 0
        self._last_save_time = time.time()
        self._metrics.saves += 1
        self._metrics.bytes_written += bytes_written

        logger.debug(
            "Save completed, state reset", extra={"bytes_written": bytes_written}
        )

    def force_save(self) -> bool:
        """Force an immediate save regardless of thresholds.

        Call this at session end or before critical operations.

        Returns:
            True if dirty (save should occur)
        """
        if not self._dirty:
            logger.debug("Force save called but not dirty")
            return False

        self._metrics.force_saves += 1

        logger.info("Force save triggered", extra={"operations": self._operation_count})
        return True

    @property
    def is_dirty(self) -> bool:
        """Check if there are unsaved operations."""
        return self._dirty

    @property
    def operation_count(self) -> int:
        """Number of operations since last save."""
        return self._operation_count

    @property
    def time_since_last_save(self) -> float:
        """Seconds since last save."""
        return time.time() - self._last_save_time

    @property
    def max_data_loss_operations(self) -> int:
        """Maximum operations at risk of loss."""
        return self._threshold - 1

    @property
    def max_data_loss_time(self) -> float:
        """Maximum time window at risk of loss."""
        return self._time_window

    def get_metrics(self) -> Dict[str, Any]:
        """Get current metrics."""
        return {
            **self._metrics.to_dict(),
            "is_dirty": self._dirty,
            "operation_count": self._operation_count,
            "threshold": self._threshold,
            "time_window": self._time_window,
            "max_data_loss_operations": self.max_data_loss_operations,
            "max_data_loss_time": f"{self.max_data_loss_time:.1f}s",
        }

    def reset(self) -> None:
        """Reset the batch saver state."""
        self._dirty = False
        self._operation_count = 0
        self._last_save_time = time.time()
        self._metrics = BatchSaveMetrics()

        logger.debug("Batch saver reset")


# Default batch saver instance
_default_saver = MemoryBatchSaver()


def get_batch_saver() -> MemoryBatchSaver:
    """Get the default batch saver instance."""
    return _default_saver


def mark_dirty() -> None:
    """Mark that a memory operation occurred."""
    _default_saver.mark_dirty()


def maybe_save() -> bool:
    """Check if batch save should occur."""
    return _default_saver.maybe_save()


def on_save_completed(bytes_written: int = 0) -> None:
    """Notify that a save completed."""
    _default_saver.on_save_completed(bytes_written)


def force_save() -> bool:
    """Force an immediate save."""
    return _default_saver.force_save()


def get_batch_save_metrics() -> Dict[str, Any]:
    """Get batch save metrics."""
    return _default_saver.get_metrics()
