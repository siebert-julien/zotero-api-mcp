"""FastMCP server for zotero-api-mcp."""

from __future__ import annotations

from fastmcp import FastMCP

from zotero_api_mcp.tools.search import register_search_tools
from zotero_api_mcp.tools.items import register_item_tools
from zotero_api_mcp.tools.collections import register_collection_tools
from zotero_api_mcp.tools.notes import register_note_tools
from zotero_api_mcp.tools.annotations import register_annotation_tools
from zotero_api_mcp.tools.attachments import register_attachment_tools

mcp = FastMCP("zotero-api-mcp")

# Register all tool groups
register_search_tools(mcp)
register_item_tools(mcp)
register_collection_tools(mcp)
register_note_tools(mcp)
register_annotation_tools(mcp)
register_attachment_tools(mcp)


def create_server() -> FastMCP:
    """Create and return the configured MCP server."""
    return mcp
