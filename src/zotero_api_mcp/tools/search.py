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
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """Search your Zotero library for items matching various criteria.

        PURPOSE:
            The primary tool for finding items in your Zotero library. Supports
            full-text search across titles, creators, abstracts, and metadata,
            with optional filters by item type, tag, or collection.

        WHEN TO USE:
            - User asks to find papers on a topic (e.g., "find papers about machine learning")
            - User wants to list items of a certain type (e.g., "show me all books")
            - User wants to find items with a specific tag
            - User wants to browse items within a collection
            - Any time the user needs to discover what's in their Zotero library

        INPUT:
            query (str, optional): Free-text search string. Matches against title, creator
                   names, abstract, and other metadata fields.
            item_type (str, optional): Filter by Zotero item type. Common values:
                   "journalArticle", "book", "bookSection", "conferencePaper",
                   "thesis", "report", "preprint", "webpage".
            tag (str, optional): Filter to items with this exact tag name.
            collection_key (str, optional): An 8-character collection key. If provided,
                   only items within that collection are returned.
            limit (int, optional): Maximum number of results to return (1-100, default 25).

        OUTPUT:
            On success: {
                "status": "ok",
                "query": "<search query>",
                "total": <number of results>,
                "results": [
                    {
                        "key": "<8-char-key>",
                        "version": <int>,
                        "item_type": "journalArticle",
                        "title": "...",
                        "date": "...",
                        "date_added": "...",
                        "date_modified": "...",
                        "creators": "LastName, FirstName; ...",
                        "abstract": "<truncated to 500 chars>",
                        "truncated": true/false,
                        "publication": "...",
                        "doi": "...",
                        "url": "...",
                        "tags": ["tag1", "tag2"],
                        "collections": ["<key1>", ...],
                        "extra": "..."
                    },
                    ...
                ]
            }
            On invalid params: {"status": "error", "message": "Invalid search parameters: ..."}
            On invalid collection: {"status": "error", "message": "Invalid collection key: ..."}

        BEHAVIOR:
            - Abstracts are truncated to 500 characters (check "truncated" field)
            - Creator names are formatted as "LastName, FirstName" separated by semicolons
            - When collection_key is provided, searches within that collection only
            - When no query is given, returns recent items (sorted by date added)
            - Results are paginated automatically; limit controls the max returned

        EXAMPLE:
            >>> zotero_search_items(query="machine learning", limit=10)
            >>> zotero_search_items(item_type="journalArticle", tag="deep-learning")
            >>> zotero_search_items(collection_key="ABC12345", limit=50)
        """
        try:
            params = SearchParams(query=query or " ", item_type=item_type or None, limit=limit)
        except ValueError as e:
            logger.warning("Invalid search parameters: %s", e)
            return _err(f"Invalid search parameters: {e}")
        
        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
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
    def zotero_get_item(
        item_key: str,
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """Retrieve full details of a single Zotero item by its unique key.

        PURPOSE:
            Fetches the complete metadata for a specific item, including all fields
            (title, creators, abstract, publication, DOI, URL, tags, collections, extra)
            plus a list of its child items (notes, attachments, annotations).

        WHEN TO USE:
            - User asks for details about a specific paper/item
            - After searching, user wants to see the full record of a result
            - User provides an 8-character item key and wants to inspect it
            - Before updating or annotating an item, to see its current state

        INPUT:
            item_key (str): The 8-character Zotero item key.

        OUTPUT:
            On success: {
                "status": "ok",
                "item": { <full item metadata, same format as search results> },
                "children": [
                    {
                        "key": "<child-key>",
                        "item_type": "note|attachment|annotation",
                        "title": "...",
                        "content_type": "..."
                    },
                    ...
                ]
            }
            On invalid key: {"status": "error", "message": "Invalid item key: ..."}

        BEHAVIOR:
            - Validates the item key format
            - Returns the full item metadata (same format as zotero_search_items results)
            - Also returns child items (notes, file attachments, PDF annotations)
            - Abstracts are truncated to 500 characters

        EXAMPLE:
            >>> zotero_get_item("ABC12345")
        """
        if not is_valid_key(item_key):
            return _err(f"Invalid item key: {item_key}")

        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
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
    def zotero_get_item_children(
        item_key: str,
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """List all notes and file attachments belonging to a Zotero item.

        PURPOSE:
            Retrieves the child items (notes and attachments) of a parent item.
            This is useful for discovering what notes have been added and what
            files (PDFs, etc.) are attached to a given library entry.

        WHEN TO USE:
            - User wants to see what notes exist on a paper
            - User wants to find attached PDF files for an item
            - Before reading annotations, to find the attachment keys
            - Checking if a paper has associated files

        INPUT:
            item_key (str): The 8-character key of the parent Zotero item.

        OUTPUT:
            On success: {
                "status": "ok",
                "notes": [
                    {"key": "<note-key>", "note": "<html content>", "date_added": "..."},
                    ...
                ],
                "attachments": [
                    {"key": "<att-key>", "title": "...", "content_type": "...", "filename": "...", "url": "..."},
                    ...
                ]
            }
            On invalid key: {"status": "error", "message": "Invalid item key: ..."}

        BEHAVIOR:
            - Validates the item key format
            - Separates children into "notes" and "attachments" lists
            - Note content is returned as HTML (Zotero's native format)
            - Attachments include filename, content type, and URL if it's a linked attachment

        EXAMPLE:
            >>> zotero_get_item_children("ABC12345")
        """
        if not is_valid_key(item_key):
            return _err(f"Invalid item key: {item_key}")

        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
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
    def zotero_search_collections(
        query: str = "",
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """List all collections in your Zotero library, optionally filtered by name.

        PURPOSE:
            Retrieves all collections (folders) in your library. Use this to discover
            available collection keys for use with other tools, or to browse your
            organizational structure.

        WHEN TO USE:
            - User asks "what collections/folders do I have?"
            - Before using collection_key in other tools, to find the right key
            - User wants to find a specific collection by name
            - Exploring the library's organizational structure

        INPUT:
            query (str, optional): Filter collections by name (case-insensitive substring match).
                   If omitted, returns ALL collections.

        OUTPUT:
            On success: {
                "status": "ok",
                "query": "<filter>",
                "total": <count>,
                "results": [
                    {
                        "key": "<8-char-key>",
                        "name": "Collection Name",
                        "parent_key": "<parent-key or empty>",
                        "item_count": <number of items in collection>
                    },
                    ...
                ]
            }

        BEHAVIOR:
            - Returns ALL collections when query is empty
            - Filtering is case-insensitive substring match on collection name
            - Includes the parent collection key for nested collections
            - Includes the number of items in each collection

        EXAMPLE:
            >>> zotero_search_collections()
            >>> zotero_search_collections(query="machine learning")
        """
        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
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
        collection_key: str,
        limit: int = 50,
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """Retrieve all items contained within a specific Zotero collection.

        PURPOSE:
            Lists all items that belong to a given collection. This is the primary
            way to browse the contents of a collection/folder.

        WHEN TO USE:
            - User wants to see what's in a specific collection
            - After finding a collection via zotero_search_collections, user wants its contents
            - User says "show me the papers in my X folder"

        INPUT:
            collection_key (str): The 8-character key of the collection to browse.
            limit (int, optional): Maximum number of items to return (1-100, default 50).

        OUTPUT:
            On success: {
                "status": "ok",
                "collection_key": "<key>",
                "total": <count>,
                "results": [ <item objects, same format as zotero_search_items> ]
            }
            On invalid key: {"status": "error", "message": "Invalid collection key: ..."}

        BEHAVIOR:
            - Validates the collection key format
            - Returns items in the same format as zotero_search_items
            - Abstracts are truncated to 500 characters
            - Limit is clamped to the range 1-100

        EXAMPLE:
            >>> zotero_get_collection_items("ABC12345")
            >>> zotero_get_collection_items("ABC12345", limit=100)
        """
        if not is_valid_key(collection_key):
            logger.warning("Invalid collection key: %s", collection_key)
            return _err(f"Invalid collection key: {collection_key}")
        
        limit = max(MIN_SEARCH_LIMIT, min(limit, MAX_SEARCH_LIMIT))
        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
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
    def zotero_search_tags(
        query: str = "",
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """List all tags in your Zotero library, optionally filtered by name.

        PURPOSE:
            Retrieves all tags used across your library. Tags are labels you can
            assign to items for categorization. Use this to discover available
            tags before filtering items by tag.

        WHEN TO USE:
            - User asks "what tags do I have?"
            - Before using tag filters in zotero_search_items
            - Exploring the library's tagging system
            - Finding tags related to a topic

        INPUT:
            query (str, optional): Filter tags by name (case-insensitive substring match).
                   If omitted, returns ALL tags.

        OUTPUT:
            On success: {
                "status": "ok",
                "query": "<filter>",
                "total": <count>,
                "results": [
                    {"tag": "tag-name", "item_count": <number of items with this tag>},
                    ...
                ]
            }

        BEHAVIOR:
            - Returns ALL tags when query is empty
            - Filtering is case-insensitive substring match on tag name
            - Includes the count of items using each tag

        EXAMPLE:
            >>> zotero_search_tags()
            >>> zotero_search_tags(query="deep")
        """
        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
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
    def zotero_get_trash(
        limit: int = 50,
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """List items currently in the Zotero trash (deleted but not yet purged).

        PURPOSE:
            Retrieves items that have been moved to the trash. Items in trash
            can be recovered through the Zotero desktop app. This is useful for
            reviewing what has been recently deleted.

        WHEN TO USE:
            - User asks "what's in my trash?"
            - User wants to review recently deleted items before permanent removal
            - Checking if a specific item was accidentally deleted

        INPUT:
            limit (int, optional): Maximum number of trash items to return (1-100, default 50).

        OUTPUT:
            On success: {
                "status": "ok",
                "total": <count>,
                "results": [ <item objects, same format as zotero_search_items> ]
            }

        BEHAVIOR:
            - Returns items in the same format as zotero_search_items
            - Limit is clamped to the range 1-100
            - Only shows items in trash, not permanently deleted items

        EXAMPLE:
            >>> zotero_get_trash()
            >>> zotero_get_trash(limit=10)
        """
        limit = max(MIN_SEARCH_LIMIT, min(limit, MAX_SEARCH_LIMIT))
        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
        items = paginate(zot, "trash", max_items=limit)

        return _ok(
            {
                "total": len(items),
                "results": [_format_item(item) for item in items],
            }
        )

    @mcp.tool()
    def zotero_get_library_stats(
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """Get aggregate statistics about your entire Zotero library.

        PURPOSE:
            Provides a high-level overview of your library: total counts of items,
            collections, and tags, plus a breakdown of items by type (e.g., how many
            journal articles, books, etc.).

        WHEN TO USE:
            - User asks "how many papers do I have?"
            - User wants an overview of their library composition
            - Before performing bulk operations, to understand library size
            - User asks "what types of items are in my library?"

        INPUT:
            None.

        OUTPUT:
            On success: {
                "status": "ok",
                "total_items": <int>,
                "total_collections": <int>,
                "total_tags": <int>,
                "items_by_type": {
                    "journalArticle": <count>,
                    "book": <count>,
                    ...
                }
            }

        BEHAVIOR:
            - Counts all items, collections, and tags in the library
            - Groups items by their itemType for the breakdown
            - May be slower on very large libraries (fetches all items up to DEFAULT_MAX_ITEMS)

        EXAMPLE:
            >>> zotero_get_library_stats()
        """
        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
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
    def zotero_get_groups(
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """List all Zotero group libraries you have access to.

        PURPOSE:
            Retrieves all shared/group libraries. Zotero groups allow multiple
            users to collaborate on a shared library. This tool lists all groups
            you belong to with their names, descriptions, and item counts.

        WHEN TO USE:
            - User asks "what groups am I in?"
            - User wants to access a shared/group library
            - Discovering available collaborative libraries

        INPUT:
            None.

        OUTPUT:
            On success: {
                "status": "ok",
                "total": <count>,
                "results": [
                    {
                        "id": <group-id>,
                        "name": "Group Name",
                        "description": "...",
                        "items_count": <int>
                    },
                    ...
                ]
            }

        BEHAVIOR:
            - Returns all groups the authenticated user belongs to
            - Includes group name, description, and total item count
            - Group IDs are numeric (different from item/collection keys)

        EXAMPLE:
            >>> zotero_get_groups()
        """
        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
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
