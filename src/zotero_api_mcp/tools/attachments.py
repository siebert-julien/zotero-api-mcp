"""Attachment tools for Zotero."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from fastmcp import FastMCP

from zotero_api_mcp.client import get_zotero_client
from zotero_api_mcp.constants import (
    MAX_FILE_SIZE_BYTES,
    MAX_FILE_SIZE_MB,
    _err,
    _ok,
    is_valid_key,
)

logger = logging.getLogger(__name__)


def register_attachment_tools(mcp: FastMCP) -> None:
    """Register attachment tools with the MCP app."""

    @mcp.tool()
    def zotero_add_attachment(
        item_key: str,
        file_path: str = "",
        url: str = "",
        title: str = "",
    ) -> dict[str, Any]:
        """Attach a file or URL to a Zotero item.

        Args:
            item_key: The 8-character parent item key
            file_path: Path to a local file to attach (max 50 MB)
            url: URL to attach as a linked URL
            title: Optional title for the attachment

        Returns:
            Dict with attachment details

        Example:
            >>> zotero_add_attachment("ABC12345", file_path="/path/to/file.pdf")
            >>> zotero_add_attachment("ABC12345", url="https://example.com/paper.pdf", title="Example Paper")
        """
        if not is_valid_key(item_key):
            logger.warning("Invalid item key: %s", item_key)
            return _err(f"Invalid item key: {item_key}")

        zot = get_zotero_client()
        logger.info("Adding attachment to item: %s", item_key)

        if file_path:
            path = Path(file_path).expanduser()
            if not path.exists():
                logger.error("File not found: %s", file_path)
                return _err(f"File not found: {file_path}")

            # Validate file size
            file_size = path.stat().st_size
            if file_size > MAX_FILE_SIZE_BYTES:
                logger.error(
                    "File too large: %s (%.2f MB, max %d MB)",
                    file_path,
                    file_size / (1024 * 1024),
                    MAX_FILE_SIZE_MB,
                )
                return _err(
                    f"File too large: {file_size / (1024 * 1024):.2f} MB (max {MAX_FILE_SIZE_MB} MB)"
                )

            logger.info("Attaching file: %s (%.2f MB)", path.name, file_size / (1024 * 1024))
            result = zot.attachment_both(
                [(path.name, str(path))],
                parentid=item_key,
            )
            return _ok(
                {
                    "parent_key": item_key,
                    "filename": path.name,
                    "success": bool(result.get("success")),
                }
            )

        if url:
            logger.info("Attaching URL: %s", url)
            template = zot.item_template("attachment", "linked_url")
            template["url"] = url
            template["title"] = title or url
            template["parentItem"] = item_key

            result = zot.create_items([template])
            if result.get("success"):
                att_key = next(iter(result["success"].values()))
                logger.info("Attachment created: %s", att_key)
                return _ok({"attachment_key": att_key, "parent_key": item_key})
            logger.error("Failed to create attachment: %s", result)
            return _err(str(result))

        logger.warning("Either file_path or url must be provided")
        return _err("Either file_path or url must be provided")

    @mcp.tool()
    def zotero_read_attachment(attachment_key: str) -> dict[str, Any]:
        """Get information about a Zotero attachment.

        Args:
            attachment_key: The 8-character attachment item key
        """
        if not is_valid_key(attachment_key):
            logger.warning("Invalid attachment key: %s", attachment_key)
            return _err(f"Invalid attachment key: {attachment_key}")

        zot = get_zotero_client()
        logger.info("Reading attachment: %s", attachment_key)
        item = zot.item(attachment_key)
        data = item.get("data", {})

        return _ok(
            {
                "key": attachment_key,
                "title": data.get("title", ""),
                "content_type": data.get("contentType", ""),
                "filename": data.get("filename", ""),
                "url": data.get("url", ""),
                "md5": data.get("md5", ""),
                "mtime": data.get("mtime", ""),
                "file_size": data.get("fileSize", 0),
                "link_mode": data.get("linkMode", ""),
            }
        )
