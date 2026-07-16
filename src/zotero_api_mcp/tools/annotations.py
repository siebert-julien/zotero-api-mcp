"""Annotation tools for Zotero."""

from __future__ import annotations

import logging
from typing import Any

from fastmcp import FastMCP

from zotero_api_mcp.client import get_zotero_client
from zotero_api_mcp.constants import _err, _ok, is_valid_key

logger = logging.getLogger(__name__)


def register_annotation_tools(mcp: FastMCP) -> None:
    """Register annotation tools with the MCP app."""

    @mcp.tool()
    def zotero_read_annotations(item_key: str) -> dict[str, Any]:
        """Read PDF annotations for a Zotero item.

        Args:
            item_key: The 8-character parent item key
        """
        if not is_valid_key(item_key):
            logger.warning("Invalid item key: %s", item_key)
            return _err(f"Invalid item key: {item_key}")

        zot = get_zotero_client()
        logger.info("Reading annotations for item: %s", item_key)
        children = zot.children(item_key) or []

        annotations = []
        for child in children:
            data = child.get("data", {})
            if data.get("itemType") != "annotation":
                continue

            annotations.append(
                {
                    "key": child.get("key", ""),
                    "type": data.get("annotationType", ""),
                    "text": data.get("annotationText", ""),
                    "comment": data.get("annotationComment", ""),
                    "color": data.get("annotationColor", ""),
                    "page_label": data.get("annotationPageLabel", ""),
                    "date_modified": data.get("dateModified", ""),
                }
            )

        logger.info("Found %d annotations", len(annotations))
        return _ok(
            {
                "item_key": item_key,
                "total": len(annotations),
                "annotations": annotations,
            }
        )
