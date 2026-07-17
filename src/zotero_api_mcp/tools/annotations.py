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
    def zotero_read_annotations(
        item_key: str,
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """Read all PDF annotations (highlights, notes, comments) for a Zotero item.

        PURPOSE:
            Extracts annotations made on PDF attachments of a library item. This
            includes highlights, sticky notes, and text comments added while reading
            PDFs in Zotero's built-in reader or third-party tools.

        WHEN TO USE:
            - User asks "what are my highlights/annotations on this paper?"
            - User wants to review notes they made while reading a PDF
            - Extracting key passages from a paper for summarization or review
            - User wants to see all annotations with their colors and page numbers

        INPUT:
            item_key (str): The 8-character key of the parent Zotero item (the paper,
                   not the attachment itself).

        OUTPUT:
            On success: {
                "status": "ok",
                "item_key": "<parent-key>",
                "total": <number of annotations>,
                "annotations": [
                    {
                        "key": "<annotation-key>",
                        "type": "highlight|note|image|ink",
                        "text": "<highlighted text or note content>",
                        "comment": "<user comment on the annotation>",
                        "color": "<color code e.g. #ffd400>",
                        "page_label": "<page number or label>",
                        "date_modified": "<ISO timestamp>"
                    },
                    ...
                ]
            }
            On invalid key: {"status": "error", "message": "Invalid item key: ..."}

        BEHAVIOR:
            - Validates the parent item key format
            - Scans all child items of the parent, filtering for type "annotation"
            - Returns annotation type (highlight, note, image, ink)
            - Returns the highlighted/annotated text and any user comment
            - Includes color coding and page location for each annotation
            - Annotations are returned in the order they appear in Zotero

        EXAMPLE:
            >>> zotero_read_annotations("ABC12345")
        """
        if not is_valid_key(item_key):
            logger.warning("Invalid item key: %s", item_key)
            return _err(f"Invalid item key: {item_key}")

        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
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
