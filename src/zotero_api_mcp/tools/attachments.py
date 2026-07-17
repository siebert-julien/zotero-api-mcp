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
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """Attach a local file or a web link to an existing Zotero item.

        PURPOSE:
            Adds a file (PDF, image, etc.) from your local filesystem or a URL link
            to a library item. For local files, the file is uploaded to Zotero's
            storage. For URLs, a linked URL attachment is created.

        WHEN TO USE:
            - User wants to attach a PDF to a paper entry
            - User has a file on disk they want to associate with a Zotero item
            - User wants to link an external web resource to an item
            - After creating an item, user wants to add the full-text PDF

        INPUT:
            item_key (str): The 8-character key of the parent Zotero item.
            file_path (str, optional): Absolute or relative path to a local file.
                       Maximum file size is 50 MB.
            url (str, optional): A URL to attach as a linked resource.
            title (str, optional): Custom title for the attachment. If omitted,
                       the filename or URL is used as the title.

            NOTE: You must provide exactly one of file_path or url.

        OUTPUT:
            For file attachment success: {
                "status": "ok",
                "parent_key": "<key>",
                "filename": "<filename>",
                "success": true
            }
            For URL attachment success: {
                "status": "ok",
                "attachment_key": "<new-attachment-key>",
                "parent_key": "<key>"
            }
            On file not found: {"status": "error", "message": "File not found: ..."}
            On file too large: {"status": "error", "message": "File too large: X MB (max 50 MB)"}
            On missing input: {"status": "error", "message": "Either file_path or url must be provided"}
            On invalid key: {"status": "error", "message": "Invalid item key: ..."}

        BEHAVIOR:
            - Validates the parent item key format
            - For file_path: checks file exists and size <= 50 MB before uploading
            - For url: creates a "linked_url" type attachment (no file upload)
            - File uploads use Zotero's attachment_both method (uploads + links)
            - Only one of file_path or url is processed; file_path takes precedence

        EXAMPLE:
            >>> zotero_add_attachment("ABC12345", file_path="/path/to/paper.pdf")
            >>> zotero_add_attachment("ABC12345", url="https://example.com/paper.pdf", title="Full Text")
        """
        if not is_valid_key(item_key):
            logger.warning("Invalid item key: %s", item_key)
            return _err(f"Invalid item key: {item_key}")

        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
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
    def zotero_read_attachment(
        attachment_key: str,
        *,
        library_id: str = "",
        library_type: str = "",
    ) -> dict[str, Any]:
        """Get detailed information about a Zotero attachment item.

        PURPOSE:
            Retrieves metadata about an attachment (file or link) including its
            filename, content type, file size, MD5 hash, and link mode. This is
            useful for inspecting attachment properties before downloading or
            processing files.

        WHEN TO USE:
            - User wants to see details about a specific attachment
            - Before downloading a file, to check its size and type
            - Checking whether an attachment is a stored file or a linked URL
            - Verifying file integrity via MD5 hash

        INPUT:
            attachment_key (str): The 8-character key of the attachment item.

        OUTPUT:
            On success: {
                "status": "ok",
                "key": "<attachment-key>",
                "title": "<attachment title>",
                "content_type": "<MIME type e.g. application/pdf>",
                "filename": "<original filename>",
                "url": "<URL if linked attachment>",
                "md5": "<MD5 hash>",
                "mtime": "<modification timestamp>",
                "file_size": <bytes as integer>,
                "link_mode": "imported_file|linked_file|linked_url"
            }
            On invalid key: {"status": "error", "message": "Invalid attachment key: ..."}

        BEHAVIOR:
            - Validates the attachment key format
            - Returns all available metadata fields for the attachment
            - link_mode indicates how the attachment is stored:
              - "imported_file": file stored in Zotero's storage
              - "linked_file": file linked from local filesystem
              - "linked_url": web URL reference

        EXAMPLE:
            >>> zotero_read_attachment("XYZ12345")
        """
        if not is_valid_key(attachment_key):
            logger.warning("Invalid attachment key: %s", attachment_key)
            return _err(f"Invalid attachment key: {attachment_key}")

        zot = get_zotero_client(library_id=library_id or None, library_type=library_type or None)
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
