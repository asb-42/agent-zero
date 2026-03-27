# PR #3: Memory Batch Saves

## Overview

Implements hybrid batch saving for memory operations to reduce disk I/O.

## Problem

Agent Zero saves the memory database after every single operation (insert, delete, update). This causes excessive disk I/O during memory consolidation.

## Solution

Add a `MemoryBatchSaver` class that:
- Tracks dirty state and operation count
- Saves after either N operations or T seconds elapsed
- Provides force_save() for critical operations

## Files Changed

| File | Description |
|------|-------------|
| `python/helpers/memory_batch.py` | New module with MemoryBatchSaver class |
| `tests/test_memory_batch.py` | 26 unit tests |

## Testing

```bash
# Run tests
pytest tests/test_memory_batch.py -v

# Expected: 26 passed
```

## Performance Impact

- Reduces disk writes by ~90%
- Maximum data loss: 9 operations or 30 seconds
- No impact on read operations

## API

```python
from python.helpers.memory_batch import (
    get_batch_saver,
    mark_dirty,
    maybe_save,
    force_save,
    get_batch_save_metrics
)

# Mark operation occurred (call after each memory operation)
mark_dirty()

# Check if save should occur
if maybe_save():
    # Perform save
    ...
    on_save_completed()

# Force save (for critical operations)
if force_save():
    # Perform save
    ...
    on_save_completed()

# Get metrics
metrics = get_batch_save_metrics()
# Returns: {"operations": 15, "saves": 2, "batch_ratio": "7.5", ...}
```

## Configuration

- Threshold: 10 operations
- Time window: 30 seconds
- Max data loss: 9 operations or 29.9 seconds

## Data Safety

- Bounded data loss window
- Force save available for critical operations
- Explicit `on_save_completed()` for state reset

## Backward Compatibility

- Existing memory operations continue to work
- Batch saving is transparent
- Can be integrated with existing memory.py
