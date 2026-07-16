"""Annotation tools for Zotero."""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from zotero_api_mcp.client import get_zotero_client
from zotero_api_mcp.constants import _ok


def register_annotation_tools(mcp: FastMCP) -> None:
    """Register annotation tools with the MCP app."""

    @mcp.tool()
    def zotero_read_annotations(item_key: str) -> dict[str, Any]:
        """Read PDF annotations for a Zotero item.

        Args:
            item_key: The 8-character parent item key
        """
        zot = get_zotero_client()
        children = zot.children(item_key) or []

        annotations = []
        for child in children:
            data = child.get("data", {})
            if data.get("itemType") != "annotation":
                continue

            annotations.append({
                "key": child.get("key", ""),
                "type": data.get("annotationType", ""),
                "text": data.get("annotationText", ""),
                "comment": data.get("annotationComment", ""),
                "color": data.get("annotationColor", ""),
                "page_label": data.get("annotationPageLabel", ""),
                "date_modified": data.get("dateModified", ""),
            })

        return _ok({
            "item_key": item_key,
            "total": len(annotations),
            "annotations": annotations,
        })
