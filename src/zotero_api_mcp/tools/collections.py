"""Collection management tools for Zotero."""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from zotero_api_mcp.client import get_zotero_client
from zotero_api_mcp.constants import _err, _ok


def register_collection_tools(mcp: FastMCP) -> None:
    """Register collection management tools with the MCP app."""

    @mcp.tool()
    def zotero_create_collection(name: str, parent_key: str = "") -> dict[str, Any]:
        """Create a new Zotero collection.

        Args:
            name: Name for the new collection
            parent_key: Optional parent collection key for nesting
        """
        zot = get_zotero_client()
        payload = {"name": name}
        if parent_key:
            payload["parentCollection"] = parent_key

        result = zot.create_collections([payload])
        if result.get("success"):
            new_key = next(iter(result["success"].values()))
            return _ok({"collection_key": new_key, "name": name})
        return _err(str(result))

    @mcp.tool()
    def zotero_add_to_collection(item_keys: list[str], collection_key: str) -> dict[str, Any]:
        """Add items to a Zotero collection.

        Args:
            item_keys: List of 8-character item keys to add
            collection_key: The 8-character collection key
        """
        zot = get_zotero_client()
        added = []
        failed = []

        for key in item_keys:
            try:
                zot.addto_collection(collection_key, zot.item(key))
                added.append(key)
            except Exception as e:
                failed.append({"key": key, "error": str(e)})

        return _ok({
            "collection_key": collection_key,
            "added": added,
            "failed": failed,
            "success": len(failed) == 0,
        })

    @mcp.tool()
    def zotero_remove_from_collection(item_keys: list[str], collection_key: str) -> dict[str, Any]:
        """Remove items from a Zotero collection.

        Args:
            item_keys: List of 8-character item keys to remove
            collection_key: The 8-character collection key
        """
        zot = get_zotero_client()
        removed = []
        failed = []

        for key in item_keys:
            try:
                zot.removefrom_collection(collection_key, zot.item(key))
                removed.append(key)
            except Exception as e:
                failed.append({"key": key, "error": str(e)})

        return _ok({
            "collection_key": collection_key,
            "removed": removed,
            "failed": failed,
            "success": len(failed) == 0,
        })
