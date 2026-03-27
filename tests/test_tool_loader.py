"""Comprehensive tests for lazy tool loading.

Tests cover:
- Core tools always loaded
- Recently used tool tracking
- Lazy loading behavior
- Metrics tracking
- Edge cases
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

"""

import pytest
from unittest.mock import patch


class TestLazyToolLoader:
    """Test suite for LazyToolLoader class."""

    def setup_method(self):
        """Create fresh loader for each test."""
        from python.helpers.tool_loader import LazyToolLoader

        self.loader = LazyToolLoader(max_recent=5)

    # =========================================================================
    # Core Tools Tests
    # =========================================================================

    def test_core_tools_always_loaded(self):
        """Verify core tools are always included."""
        from python.helpers.tool_loader import CORE_TOOLS

        all_tools = ["code_exe", "browser", "memory", "response", "other"]
        to_load = self.loader.get_tools_to_load(all_tools, lazy_loading=True)

        for tool in CORE_TOOLS:
            assert tool in to_load

    def test_core_tools_loaded_without_lazy(self):
        """Verify core tools loaded even when lazy loading off."""
        from python.helpers.tool_loader import CORE_TOOLS

        all_tools = ["code_exe", "browser", "other"]
        to_load = self.loader.get_tools_to_load(all_tools, lazy_loading=False)

        assert "code_exe" in to_load
        assert "browser" in to_load
        assert "other" in to_load

    # =========================================================================
    # Recently Used Tests
    # =========================================================================

    def test_recently_used_recorded(self):
        """Verify tool usage is recorded."""
        self.loader.record_tool_use("browser")
        self.loader.record_tool_use("code_exe")

        recent = self.loader.get_recently_used()
        assert "browser" in recent
        assert "code_exe" in recent

    def test_recently_used_limited(self):
        """Verify recently used list is limited."""
        for i in range(10):
            self.loader.record_tool_use(f"tool_{i}")

        recent = self.loader.get_recently_used()
        assert len(recent) <= self.loader._max_recent

    def test_recently_used_no_duplicates(self):
        """Verify duplicate usage doesn't create duplicates."""
        self.loader.record_tool_use("browser")
        self.loader.record_tool_use("browser")
        self.loader.record_tool_use("browser")

        recent = self.loader.get_recently_used()
        assert recent.count("browser") == 1

    def test_recently_used_order(self):
        """Verify most recent is at end."""
        self.loader.record_tool_use("first")
        self.loader.record_tool_use("second")
        self.loader.record_tool_use("third")

        recent = self.loader.get_recently_used()
        assert recent[-1] == "third"
        assert recent[0] == "first"

    # =========================================================================
    # Lazy Loading Tests
    # =========================================================================

    def test_lazy_loading_skips_non_recent(self):
        """Verify lazy loading skips non-core, non-recent tools."""
        all_tools = ["code_exe", "browser", "other_tool"]

        to_load = self.loader.get_tools_to_load(all_tools, lazy_loading=True)

        assert "code_exe" in to_load
        assert "browser" in to_load
        assert "other_tool" not in to_load

    def test_lazy_loading_includes_recent(self):
        """Verify lazy loading includes recently used tools."""
        all_tools = ["code_exe", "special_tool"]
        self.loader.record_tool_use("special_tool")

        to_load = self.loader.get_tools_to_load(all_tools, lazy_loading=True)

        assert "special_tool" in to_load

    def test_lazy_loading_disabled(self):
        """Verify all tools loaded when lazy loading disabled."""
        all_tools = ["code_exe", "browser", "other1", "other2", "other3"]

        to_load = self.loader.get_tools_to_load(all_tools, lazy_loading=False)

        assert len(to_load) == 5

    # =========================================================================
    # Should Load Tool Tests
    # =========================================================================

    def test_should_load_core_tool(self):
        """Verify core tools should be loaded."""
        assert self.loader.should_load_tool("code_exe", lazy_loading=True)
        assert self.loader.should_load_tool("browser", lazy_loading=True)
        assert self.loader.should_load_tool("memory", lazy_loading=True)
        assert self.loader.should_load_tool("response", lazy_loading=True)

    def test_should_load_recent_tool(self):
        """Verify recent tools should be loaded."""
        self.loader.record_tool_use("special_tool")
        assert self.loader.should_load_tool("special_tool", lazy_loading=True)

    def test_should_not_load_non_recent(self):
        """Verify non-recent, non-core tools should not be loaded."""
        assert not self.loader.should_load_tool("random_tool", lazy_loading=True)

    def test_should_load_any_when_lazy_off(self):
        """Verify any tool should be loaded when lazy loading off."""
        assert self.loader.should_load_tool("random_tool", lazy_loading=False)

    # =========================================================================
    # Metrics Tests
    # =========================================================================

    def test_metrics_tracks_loaded(self):
        """Verify metrics tracks loaded tools."""
        all_tools = ["code_exe", "browser", "other"]
        self.loader.get_tools_to_load(all_tools, lazy_loading=True)

        metrics = self.loader.get_metrics()
        assert metrics["tools_loaded"] == 2  # code_exe, browser

    def test_metrics_tracks_skipped(self):
        """Verify metrics tracks skipped tools."""
        all_tools = ["code_exe", "browser", "other"]
        self.loader.get_tools_to_load(all_tools, lazy_loading=True)

        metrics = self.loader.get_metrics()
        assert metrics["tools_skipped"] == 1  # other

    def test_metrics_calculates_skip_rate(self):
        """Verify metrics calculates skip rate."""
        all_tools = ["code_exe", "browser", "other1", "other2"]
        self.loader.get_tools_to_load(all_tools, lazy_loading=True)

        metrics = self.loader.get_metrics()
        assert metrics["skip_rate"] == "50.00%"

    def test_metrics_estimates_tokens_saved(self):
        """Verify metrics estimates token savings."""
        all_tools = ["code_exe", "browser", "other1", "other2"]
        self.loader.get_tools_to_load(all_tools, lazy_loading=True)

        metrics = self.loader.get_metrics()
        assert metrics["total_tokens_saved"] == 800  # 2 skipped * 400 tokens

    # =========================================================================
    # Edge Case Tests
    # =========================================================================

    def test_empty_tools_list(self):
        """Verify empty tools list is handled."""
        to_load = self.loader.get_tools_to_load([], lazy_loading=True)
        assert to_load == []

    def test_only_core_tools(self):
        """Verify only core tools are loaded."""
        all_tools = ["code_exe", "browser", "memory", "response"]
        to_load = self.loader.get_tools_to_load(all_tools, lazy_loading=True)
        assert len(to_load) == 4

    def test_clear_recent(self):
        """Verify clear_recent works."""
        self.loader.record_tool_use("tool1")
        self.loader.record_tool_use("tool2")

        self.loader.clear_recent()

        assert self.loader.get_recently_used() == []


class TestExtractToolName:
    """Test suite for extract_tool_name function."""

    def test_extract_normal_name(self):
        """Verify normal tool name extraction."""
        from python.helpers.tool_loader import extract_tool_name

        assert extract_tool_name("agent.system.tool.code_exe.md") == "code_exe"
        assert extract_tool_name("agent.system.tool.browser.md") == "browser"

    def test_extract_no_prefix(self):
        """Verify extraction without prefix."""
        from python.helpers.tool_loader import extract_tool_name

        assert extract_tool_name("some_file.md") == "some_file"

    def test_extract_no_suffix(self):
        """Verify extraction without suffix."""
        from python.helpers.tool_loader import extract_tool_name

        assert extract_tool_name("agent.system.tool.memory") == "memory"

    def test_extract_full_path(self):
        """Verify extraction from full path."""
        from python.helpers.tool_loader import extract_tool_name

        assert extract_tool_name("/path/to/agent.system.tool.response.md") == "response"


class TestModuleLevelFunctions:
    """Test suite for module-level convenience functions."""

    def test_get_tool_loader(self):
        """Verify get_tool_loader returns instance."""
        from python.helpers.tool_loader import get_tool_loader

        loader = get_tool_loader()
        assert loader is not None

    def test_record_tool_use(self):
        """Verify record_tool_use function works."""
        from python.helpers.tool_loader import record_tool_use, get_tool_loader

        record_tool_use("test_tool")

        loader = get_tool_loader()
        assert "test_tool" in loader.get_recently_used()

    def test_get_tools_to_load(self):
        """Verify get_tools_to_load function works."""
        from python.helpers.tool_loader import get_tools_to_load

        all_tools = ["code_exe", "browser", "other"]
        to_load = get_tools_to_load(all_tools, lazy_loading=True)

        assert "code_exe" in to_load
        assert "browser" in to_load

    def test_should_load_tool(self):
        """Verify should_load_tool function works."""
        from python.helpers.tool_loader import should_load_tool

        assert should_load_tool("code_exe", lazy_loading=True)
        assert not should_load_tool("random_tool", lazy_loading=True)

    def test_get_tool_loading_metrics(self):
        """Verify get_tool_loading_metrics returns dict."""
        from python.helpers.tool_loader import get_tool_loading_metrics

        metrics = get_tool_loading_metrics()
        assert isinstance(metrics, dict)
        assert "tools_loaded" in metrics


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
