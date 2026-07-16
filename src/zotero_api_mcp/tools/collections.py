"""Collection management tools for Zotero."""

from __future__ import annotations

import logging
from typing import Any

from fastmcp import FastMCP

from zotero_api_mcp.client import get_zotero_client
from zotero_api_mcp.constants import _err, _ok, is_valid_key
from zotero_api_mcp.tools.items import _batch_operation

logger = logging.getLogger(__name__)


def register_collection_tools(mcp: FastMCP) -> None:
    """Register collection management tools with the MCP app."""

    @mcp.tool()
    def zotero_create_collection(name: str, parent_key: str = "") -> dict[str, Any]:
        """Create a new Zotero collection.

        Args:
            name: Name for the new collection
            parent_key: Optional parent collection key for nesting

        Returns:
            Dict with 'collection_key' and 'name'

        Example:
            >>> zotero_create_collection("My Papers")
            >>> zotero_create_collection("Subcollection", parent_key="ABC12345")
        """
        if parent_key and not is_valid_key(parent_key):
            logger.warning("Invalid parent collection key: %s", parent_key)
            return _err(f"Invalid parent collection key: {parent_key}")

        zot = get_zotero_client()
        logger.info("Creating collection: %s", name)
        payload = {"name": name}
        if parent_key:
            payload["parentCollection"] = parent_key

        result = zot.create_collections([payload])
        if result.get("success"):
            new_key = next(iter(result["success"].values()))
            logger.info("Collection created: %s", new_key)
            return _ok({"collection_key": new_key, "name": name})
        logger.error("Failed to create collection: %s", result)
        return _err(str(result))

    @mcp.tool()
    def zotero_add_to_collection(
        item_keys: list[str], collection_key: str
    ) -> dict[str, Any]:
        """Add items to a Zotero collection.

        Args:
            item_keys: List of 8-character item keys to add
            collection_key: The 8-character collection key

        Returns:
            Dict with 'collection_key', 'added', and 'failed' lists

        Example:
            >>> zotero_add_to_collection(["ABC12345", "DEF67890"], "COL12345")
        """
        if not is_valid_key(collection_key):
            logger.warning("Invalid collection key: %s", collection_key)
            return _err(f"Invalid collection key: {collection_key}")

        zot = get_zotero_client()
        logger.info("Adding %d items to collection: %s", len(item_keys), collection_key)

        def _add_one(key: str) -> None:
            zot.addto_collection(collection_key, zot.item(key))

        result = _batch_operation(zot, item_keys, _add_one, "added")
        result["collection_key"] = collection_key
        return result

    @mcp.tool()
    def zotero_remove_from_collection(
        item_keys: list[str], collection_key: str
    ) -> dict[str, Any]:
        """Remove items from a Zotero collection.

        Args:
            item_keys: List of 8-character item keys to remove
            collection_key: The 8-character collection key
        """
        if not is_valid_key(collection_key):
            logger.warning("Invalid collection key: %s", collection_key)
            return _err(f"Invalid collection key: {collection_key}")

        zot = get_zotero_client()
        logger.info("Removing %d items from collection: %s", len(item_keys), collection_key)

        def _remove_one(key: str) -> None:
            zot.removefrom_collection(collection_key, zot.item(key))  # type: ignore[attr-defined]

        result = _batch_operation(zot, item_keys, _remove_one, "removed")
        result["collection_key"] = collection_key
        return result
