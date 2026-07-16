"""Search and discovery tools for Zotero."""

from __future__ import annotations

import logging
from typing import Any

from fastmcp import FastMCP

from zotero_api_mcp.client import get_zotero_client, paginate
from zotero_api_mcp.constants import (
    _err,
    _ok,
    is_valid_key,
    MAX_ABSTRACT_LENGTH,
    DEFAULT_MAX_ITEMS,
    MIN_SEARCH_LIMIT,
    MAX_SEARCH_LIMIT,
)
from zotero_api_mcp.models import SearchParams

logger = logging.getLogger(__name__)


def _format_item(item: dict) -> dict[str, Any]:
    """Format a Zotero item into a clean dict for MCP responses."""
    data = item.get("data", {})
    abstract = data.get("abstractNote") or ""
    truncated = len(abstract) > MAX_ABSTRACT_LENGTH
    return {
        "key": item.get("key", ""),
        "version": item.get("version", 0),
        "item_type": data.get("itemType", ""),
        "title": data.get("title", ""),
        "date": data.get("date", ""),
        "date_added": data.get("dateAdded", ""),
        "date_modified": data.get("dateModified", ""),
        "creators": _format_creators(data.get("creators", [])),
        "abstract": abstract[:MAX_ABSTRACT_LENGTH],
        "truncated": truncated,
        "publication": data.get("publicationTitle", ""),
        "doi": data.get("DOI", ""),
        "url": data.get("url", ""),
        "tags": [t.get("tag", "") for t in data.get("tags", [])],
        "collections": data.get("collections", []),
        "extra": data.get("extra", ""),
    }


def _format_creators(creators: list[dict]) -> str:
    """Format creator names into a string."""
    names = []
    for c in creators:
        if "name" in c:
            names.append(c["name"])
        elif "firstName" in c and "lastName" in c:
            names.append(f"{c['lastName']}, {c['firstName']}")
        elif "lastName" in c:
            names.append(c["lastName"])
    return "; ".join(names) if names else ""


def register_search_tools(mcp: FastMCP) -> None:
    """Register all search and discovery tools with the MCP app."""

    @mcp.tool()
    def zotero_search_items(
        query: str = "",
        item_type: str = "",
        tag: str = "",
        collection_key: str = "",
        limit: int = 25,
    ) -> dict[str, Any]:
        """Search Zotero items by query, type, tag, or collection.

        Args:
            query: Search text (matches title, creator, abstract, etc.)
            item_type: Filter by item type (e.g. 'journalArticle', 'book')
            tag: Filter by tag name
            collection_key: Filter by collection key
            limit: Maximum results (1-100)

        Returns:
            Dict with 'query', 'total', and 'results' list

        Example:
            >>> zotero_search_items(query="machine learning", limit=10)
            >>> zotero_search_items(item_type="journalArticle", tag="deep-learning")
            >>> zotero_search_items(collection_key="ABC12345", limit=50)
        """
        try:
            params = SearchParams(query=query or " ", item_type=item_type or None, limit=limit)
        except ValueError as e:
            logger.warning("Invalid search parameters: %s", e)
            return _err(f"Invalid search parameters: {e}")
        
        zot = get_zotero_client()
        logger.info("Searching Zotero with query='%s', limit=%d", params.query or "", params.limit)

        kwargs: dict[str, Any] = {}
        if params.query and params.query != " ":
            kwargs["q"] = params.query
        if params.item_type:
            kwargs["itemType"] = params.item_type
        if tag:
            kwargs["tag"] = tag

        if collection_key:
            if not is_valid_key(collection_key):
                logger.warning("Invalid collection key: %s", collection_key)
                return _err(f"Invalid collection key: {collection_key}")
            logger.debug("Searching in collection: %s", collection_key)
            items = paginate(zot, "collection_items", collection_key, max_items=params.limit)
        else:
            items = paginate(zot, "items", max_items=params.limit, **kwargs)

        logger.info("Found %d items", len(items))
        return _ok(
            {
                "query": query,
                "total": len(items),
                "results": [_format_item(item) for item in items],
            }
        )

    @mcp.tool()
    def zotero_get_item(item_key: str) -> dict[str, Any]:
        """Get full details for a specific Zotero item by its key.

        Args:
            item_key: The 8-character Zotero item key

        Returns:
            Dict with item details including title, creators, abstract, etc.

        Example:
            >>> zotero_get_item("ABC12345")
        """
        if not is_valid_key(item_key):
            return _err(f"Invalid item key: {item_key}")

        zot = get_zotero_client()
        item = zot.item(item_key)
        children = zot.children(item_key) or []

        return _ok(
            {
                "item": _format_item(item),
                "children": [
                    {
                        "key": c.get("key", ""),
                        "item_type": c.get("data", {}).get("itemType", ""),
                        "title": c.get("data", {}).get("title", ""),
                        "content_type": c.get("data", {}).get("contentType", ""),
                    }
                    for c in children
                ],
            }
        )

    @mcp.tool()
    def zotero_get_item_children(item_key: str) -> dict[str, Any]:
        """Get notes and attachments for a Zotero item.

        Args:
            item_key: The 8-character Zotero item key
        """
        if not is_valid_key(item_key):
            return _err(f"Invalid item key: {item_key}")

        zot = get_zotero_client()
        children = zot.children(item_key) or []

        notes = []
        attachments = []
        for c in children:
            data = c.get("data", {})
            if data.get("itemType") == "note":
                notes.append(
                    {
                        "key": c.get("key", ""),
                        "note": data.get("note", ""),
                        "date_added": data.get("dateAdded", ""),
                    }
                )
            elif data.get("itemType") == "attachment":
                attachments.append(
                    {
                        "key": c.get("key", ""),
                        "title": data.get("title", ""),
                        "content_type": data.get("contentType", ""),
                        "filename": data.get("filename", ""),
                        "url": data.get("url", ""),
                    }
                )

        return _ok({"notes": notes, "attachments": attachments})

    @mcp.tool()
    def zotero_search_collections(query: str = "") -> dict[str, Any]:
        """List or search Zotero collections.

        Args:
            query: Optional search text to filter collections by name
        """
        zot = get_zotero_client()
        collections = paginate(zot, "collections")

        results = []
        for c in collections:
            data = c.get("data", {})
            name = data.get("name", "")
            if query and query.lower() not in name.lower():
                continue
            results.append(
                {
                    "key": c.get("key", ""),
                    "name": name,
                    "parent_key": data.get("parentCollection", ""),
                    "item_count": c.get("meta", {}).get("numItems", 0),
                }
            )

        return _ok({"query": query, "total": len(results), "results": results})

    @mcp.tool()
    def zotero_get_collection_items(
        collection_key: str, limit: int = 50
    ) -> dict[str, Any]:
        """Get items in a specific Zotero collection.

        Args:
            collection_key: The 8-character collection key
            limit: Maximum results (1-100)

        Returns:
            Dict with 'collection_key', 'total', and 'results' list

        Example:
            >>> zotero_get_collection_items("ABC12345")
            >>> zotero_get_collection_items("ABC12345", limit=100)
        """
        if not is_valid_key(collection_key):
            logger.warning("Invalid collection key: %s", collection_key)
            return _err(f"Invalid collection key: {collection_key}")
        
        limit = max(MIN_SEARCH_LIMIT, min(limit, MAX_SEARCH_LIMIT))
        zot = get_zotero_client()
        logger.info("Getting items from collection: %s", collection_key)
        items = paginate(zot, "collection_items", collection_key, max_items=limit)

        return _ok(
            {
                "collection_key": collection_key,
                "total": len(items),
                "results": [_format_item(item) for item in items],
            }
        )

    @mcp.tool()
    def zotero_search_tags(query: str = "") -> dict[str, Any]:
        """List or search Zotero tags.

        Args:
            query: Optional search text to filter tags by name
        """
        zot = get_zotero_client()
        tags = paginate(zot, "tags")

        results = []
        for t in tags:
            tag_name = t.get("tag", "") if isinstance(t, dict) else str(t)
            if query and query.lower() not in tag_name.lower():
                continue
            results.append(
                {
                    "tag": tag_name,
                    "item_count": (
                        t.get("meta", {}).get("numItems", 0)
                        if isinstance(t, dict)
                        else 0
                    ),
                }
            )

        return _ok({"query": query, "total": len(results), "results": results})

    @mcp.tool()
    def zotero_get_trash(limit: int = 50) -> dict[str, Any]:
        """List items in the Zotero trash.

        Args:
            limit: Maximum results (1-100)
        """
        limit = max(MIN_SEARCH_LIMIT, min(limit, MAX_SEARCH_LIMIT))
        zot = get_zotero_client()
        items = paginate(zot, "trash", max_items=limit)

        return _ok(
            {
                "total": len(items),
                "results": [_format_item(item) for item in items],
            }
        )

    @mcp.tool()
    def zotero_get_library_stats() -> dict[str, Any]:
        """Get statistics about the Zotero library."""
        zot = get_zotero_client()
        collections = paginate(zot, "collections")
        tags = paginate(zot, "tags")

        # Count items by type
        items = paginate(zot, "items", max_items=DEFAULT_MAX_ITEMS)
        type_counts: dict[str, int] = {}
        for item in items:
            itype = item.get("data", {}).get("itemType", "unknown")
            type_counts[itype] = type_counts.get(itype, 0) + 1

        return _ok(
            {
                "total_items": len(items),
                "total_collections": len(collections),
                "total_tags": len(tags),
                "items_by_type": type_counts,
            }
        )

    @mcp.tool()
    def zotero_get_groups() -> dict[str, Any]:
        """List Zotero group libraries."""
        zot = get_zotero_client()
        groups = paginate(zot, "groups")

        return _ok(
            {
                "total": len(groups),
                "results": [
                    {
                        "id": g.get("id", ""),
                        "name": g.get("data", {}).get("name", ""),
                        "description": g.get("data", {}).get("description", ""),
                        "items_count": g.get("meta", {}).get("numItems", 0),
                    }
                    for g in groups
                ],
            }
        )
