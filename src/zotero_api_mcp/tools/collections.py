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
    def zotero_create_collection(
        name: str,
        parent_key: str = "",
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """Create a new collection (folder) in your Zotero library.

        PURPOSE:
            Creates a new collection in Zotero, optionally nested under a parent collection.
            Collections are used to organize items into hierarchical folders.

        WHEN TO USE:
            - User wants to create a new folder/category for organizing papers
            - User wants to create a sub-collection within an existing collection
            - Setting up an organizational structure for a research project

        INPUT:
            name (str): The display name for the new collection.
            parent_key (str, optional): An 8-character key of an existing parent collection.
                       If provided, the new collection is nested under that parent.
                       If omitted, the collection is created at the top level.

        OUTPUT:
            On success: {"status": "ok", "collection_key": "<8-char-key>", "name": "..."}
            On invalid parent: {"status": "error", "message": "Invalid parent collection key: ..."}
            On API failure: {"status": "error", "message": "<error details>"}

        BEHAVIOR:
            - Validates the parent_key format if provided (must be 8 alphanumeric chars)
            - Creates the collection via the Zotero API
            - Returns the newly assigned 8-character collection key

        EXAMPLE:
            >>> zotero_create_collection("My Papers")
            >>> zotero_create_collection("Subfolder", parent_key="ABC12345")
        """
        if parent_key and not is_valid_key(parent_key):
            logger.warning("Invalid parent collection key: %s", parent_key)
            return _err(f"Invalid parent collection key: {parent_key}")

        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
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
        item_keys: list[str],
        collection_key: str,
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """Add one or more items to a Zotero collection.

        PURPOSE:
            Associates existing library items with a collection. An item can belong
            to multiple collections simultaneously. Supports batch adding of multiple
            items in a single call.

        WHEN TO USE:
            - User wants to organize items into a collection/folder
            - After importing papers, user wants to categorize them
            - Batch organizing multiple items at once

        INPUT:
            item_keys (list[str]): List of 8-character Zotero item keys to add.
            collection_key (str): The 8-character key of the target collection.

        OUTPUT:
            On success: {"status": "ok", "added": ["<key1>", ...], "failed": [], "collection_key": "...", "success": true}
            On partial failure: {"status": "ok", "added": [...], "failed": [{"key": "...", "error": "..."}], "collection_key": "...", "success": false}
            On invalid collection: {"status": "error", "message": "Invalid collection key: ..."}

        BEHAVIOR:
            - Validates the collection_key format
            - Processes each item individually (best-effort batch)
            - Items that fail are collected in the "failed" list with error details
            - Items already in the collection are not duplicated

        EXAMPLE:
            >>> zotero_add_to_collection(["ABC12345", "DEF67890"], "COL12345")
        """
        if not is_valid_key(collection_key):
            logger.warning("Invalid collection key: %s", collection_key)
            return _err(f"Invalid collection key: {collection_key}")

        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
        logger.info("Adding %d items to collection: %s", len(item_keys), collection_key)

        def _add_one(key: str) -> None:
            zot.addto_collection(collection_key, zot.item(key))

        result = _batch_operation(zot, item_keys, _add_one, "added")
        result["collection_key"] = collection_key
        return result

    @mcp.tool()
    def zotero_remove_from_collection(
        item_keys: list[str],
        collection_key: str,
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """Remove one or more items from a Zotero collection.

        PURPOSE:
            Dissociates items from a collection without deleting the items themselves.
            The items remain in the library and in any other collections they belong to.
            Supports batch removal of multiple items in a single call.

        WHEN TO USE:
            - User wants to un-categorize items from a specific collection
            - Reorganizing items between collections
            - Cleaning up a collection without deleting the items

        INPUT:
            item_keys (list[str]): List of 8-character Zotero item keys to remove.
            collection_key (str): The 8-character key of the collection to remove from.

        OUTPUT:
            On success: {"status": "ok", "removed": ["<key1>", ...], "failed": [], "collection_key": "...", "success": true}
            On partial failure: {"status": "ok", "removed": [...], "failed": [{"key": "...", "error": "..."}], "collection_key": "...", "success": false}
            On invalid collection: {"status": "error", "message": "Invalid collection key: ..."}

        BEHAVIOR:
            - Validates the collection_key format
            - Processes each item individually (best-effort batch)
            - Items that fail are collected in the "failed" list with error details
            - Items are NOT deleted from the library, only removed from this collection

        EXAMPLE:
            >>> zotero_remove_from_collection(["ABC12345", "DEF67890"], "COL12345")
        """
        if not is_valid_key(collection_key):
            logger.warning("Invalid collection key: %s", collection_key)
            return _err(f"Invalid collection key: {collection_key}")

        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
        logger.info("Removing %d items from collection: %s", len(item_keys), collection_key)

        def _remove_one(key: str) -> None:
            zot.removefrom_collection(collection_key, zot.item(key))  # type: ignore[attr-defined]

        result = _batch_operation(zot, item_keys, _remove_one, "removed")
        result["collection_key"] = collection_key
        return result
