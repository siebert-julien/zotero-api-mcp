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
    def zotero_add_note(
        item_key: str,
        note_text: str,
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """Add a text note to an existing Zotero item.

        PURPOSE:
            Creates a new note and attaches it as a child of the specified item.
            Notes support HTML formatting for rich text (bold, italic, lists, links).
            This is the primary way to add your own comments, summaries, or
            observations to a library entry.

        WHEN TO USE:
            - User wants to add a comment or summary to a paper
            - User wants to record their thoughts about a specific item
            - Adding reading notes or key takeaways to a reference
            - User says "add a note to this paper saying..."

        INPUT:
            item_key (str): The 8-character key of the parent Zotero item.
            note_text (str): The note content. Supports HTML tags for formatting
                   (e.g., "<p>Paragraph</p>", "<b>bold</b>", "<i>italic</i>").
                   Plain text is also accepted and will be wrapped in <p> tags.

        OUTPUT:
            On success: {"status": "ok", "note_key": "<new-8-char-key>", "parent_key": "<item-key>"}
            On invalid key: {"status": "error", "message": "Invalid item key: ..."}
            On API failure: {"status": "error", "message": "<error details>"}

        BEHAVIOR:
            - Validates the parent item key format
            - Creates a child note item under the parent
            - Returns the newly assigned note key for future reference
            - Notes are stored as HTML in Zotero

        EXAMPLE:
            >>> zotero_add_note("ABC12345", "This paper introduces a novel approach to...")
            >>> zotero_add_note("ABC12345", "<p>Key findings:</p><ul><li>Finding 1</li><li>Finding 2</li></ul>")
        """
        if not is_valid_key(item_key):
            logger.warning("Invalid item key: %s", item_key)
            return _err(f"Invalid item key: {item_key}")

        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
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
    def zotero_read_note(
        note_key: str,
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """Read the full content of a Zotero note by its key.

        PURPOSE:
            Retrieves the complete content of a note, including any HTML formatting.
            Use this to read notes that were found via zotero_get_item_children
            or when you have a specific note key.

        WHEN TO USE:
            - User wants to read a specific note's content
            - After finding notes via zotero_get_item_children, to read full content
            - User provides a note key and wants to see what it says

        INPUT:
            note_key (str): The 8-character key of the note item.

        OUTPUT:
            On success: {
                "status": "ok",
                "key": "<note-key>",
                "note": "<HTML content of the note>",
                "title": "<note title if any>",
                "date_added": "<ISO timestamp>",
                "date_modified": "<ISO timestamp>"
            }
            On invalid key: {"status": "error", "message": "Invalid note key: ..."}

        BEHAVIOR:
            - Validates the note key format
            - Returns the full note content as HTML
            - Includes creation and modification timestamps
            - Note content preserves Zotero's HTML formatting

        EXAMPLE:
            >>> zotero_read_note("NOTE1234")
        """
        if not is_valid_key(note_key):
            logger.warning("Invalid note key: %s", note_key)
            return _err(f"Invalid note key: {note_key}")

        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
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
