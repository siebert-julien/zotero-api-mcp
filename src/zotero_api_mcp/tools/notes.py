"""Note tools for Zotero."""

from __future__ import annotations

import logging
from typing import Any

from fastmcp import FastMCP

from zotero_api_mcp.client import get_zotero_client
from zotero_api_mcp.constants import _err, _ok, is_valid_key

logger = logging.getLogger(__name__)


def register_note_tools(mcp: FastMCP) -> None:
    """Register note tools with the MCP app."""

    @mcp.tool()
    def zotero_add_note(item_key: str, note_text: str) -> dict[str, Any]:
        """Add a note to a Zotero item.

        Args:
            item_key: The 8-character parent item key
            note_text: The note content (supports HTML)

        Returns:
            Dict with 'note_key' and 'parent_key'

        Example:
            >>> zotero_add_note("ABC12345", "This is an important paper!")
            >>> zotero_add_note("ABC12345", "<p>HTML <strong>notes</strong> supported</p>")
        """
        if not is_valid_key(item_key):
            logger.warning("Invalid item key: %s", item_key)
            return _err(f"Invalid item key: {item_key}")

        zot = get_zotero_client()
        logger.info("Adding note to item: %s", item_key)
        template = zot.item_template("note")
        template["note"] = note_text
        template["parentItem"] = item_key

        result = zot.create_items([template])
        if result.get("success"):
            note_key = next(iter(result["success"].values()))
            logger.info("Note created: %s", note_key)
            return _ok({"note_key": note_key, "parent_key": item_key})
        logger.error("Failed to create note: %s", result)
        return _err(str(result))

    @mcp.tool()
    def zotero_read_note(note_key: str) -> dict[str, Any]:
        """Read a Zotero note's content.

        Args:
            note_key: The 8-character note item key
        """
        if not is_valid_key(note_key):
            logger.warning("Invalid note key: %s", note_key)
            return _err(f"Invalid note key: {note_key}")

        zot = get_zotero_client()
        logger.info("Reading note: %s", note_key)
        note = zot.item(note_key)
        data = note.get("data", {})

        return _ok(
            {
                "key": note_key,
                "note": data.get("note", ""),
                "title": data.get("title", ""),
                "date_added": data.get("dateAdded", ""),
                "date_modified": data.get("dateModified", ""),
            }
        )
