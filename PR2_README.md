# PR #2: Lazy Tool Loading

## Overview

Implements lazy loading for agent tool descriptions to reduce token consumption during message loop iterations.

## Problem

Agent Zero loads all 14 tool descriptions on every iteration, even when only 2-3 tools are actually used. This wastes ~4000 tokens per iteration.

## Solution

Add a `LazyToolLoader` class that:
- Always loads core tools (code_exe, browser, memory, response)
- Tracks recently used tools
- Only loads tools that are relevant to the current context

## Files Changed

| File | Description |
|------|-------------|
| `python/helpers/tool_loader.py` | New module with LazyToolLoader class |
| `tests/test_tool_loader.py` | 29 unit tests |

## Testing

```bash
# Run tests
pytest tests/test_tool_loader.py -v

# Expected: 29 passed
```

## Performance Impact

- Reduces tool description tokens from ~6000 to ~2000 per iteration
- Estimated 65% reduction in tool-related tokens
- Saves ~400 tokens per skipped tool

## API

```python
from python.helpers.tool_loader import (
    get_tool_loader,
    record_tool_use,
    get_tools_to_load,
    should_load_tool,
    get_tool_loading_metrics
)

# Record tool usage (call after each tool execution)
record_tool_use("browser")

# Get tools to load
tools_to_load = get_tools_to_load(all_tools, lazy_loading=True)

# Check if specific tool should be loaded
if should_load_tool("special_tool", lazy_loading=True):
    # Load tool description
    pass

# Get metrics
metrics = get_tool_loading_metrics()
# Returns: {"tools_loaded": 4, "tools_skipped": 10, "skip_rate": "71.43%", ...}
```

## Configuration

- Core tools: `code_exe`, `browser`, `memory`, `response` (always loaded)
- Max recently used: 5 tools tracked
- Token savings per tool: ~400 tokens

## Backward Compatibility

- All tools are still available (lazy loading doesn't remove functionality)
- `lazy_loading=True` by default for optimization
- Can be disabled with `lazy_loading=False`
