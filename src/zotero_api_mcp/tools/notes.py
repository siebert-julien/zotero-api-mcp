"""Note tools for Zotero."""

from __future__ import annotations

from typing import Any

from zotero_api_mcp.client import get_zotero_client


def register_note_tools(mcp) -> None:
    """Register note tools with the MCP app."""

    @mcp.tool()
    def zotero_add_note(item_key: str, note_text: str) -> dict[str, Any]:
        """Add a note to a Zotero item.

        Args:
            item_key: The 8-character parent item key
            note_text: The note content (supports HTML)
        """
        zot = get_zotero_client()
        template = zot.item_template("note")
        template["note"] = note_text
        template["parentItem"] = item_key

        result = zot.create_items([template])
        if result.get("success"):
            note_key = next(iter(result["success"].values()))
            return {"success": True, "note_key": note_key, "parent_key": item_key}
        return {"success": False, "error": str(result)}

    @mcp.tool()
    def zotero_read_note(note_key: str) -> dict[str, Any]:
        """Read a Zotero note's content.

        Args:
            note_key: The 8-character note item key
        """
        zot = get_zotero_client()
        note = zot.item(note_key)
        data = note.get("data", {})

        return {
            "key": note_key,
            "note": data.get("note", ""),
            "title": data.get("title", ""),
            "date_added": data.get("dateAdded", ""),
            "date_modified": data.get("dateModified", ""),
        }
