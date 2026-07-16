"""Shared test fixtures for zotero-api-mcp."""

from __future__ import annotations


class MockMCP:
    """Minimal mock that captures tool functions from registration.

    Usage in test files::

        from tests.conftest import MockMCP

        mcp = MockMCP()
        register_search_tools(mcp)
        my_tool = mcp.tools["zotero_search_items"]
    """

    def __init__(self):
        self._tools: dict[str, object] = {}

    def tool(self):
        def decorator(fn):
            self._tools[fn.__name__] = fn
            return fn

        return decorator

    @property
    def tools(self) -> dict[str, object]:
        return self._tools
