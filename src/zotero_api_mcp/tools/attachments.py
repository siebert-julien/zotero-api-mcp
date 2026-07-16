"""Attachment tools for Zotero."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastmcp import FastMCP

from zotero_api_mcp.client import get_zotero_client
from zotero_api_mcp.constants import _err, _ok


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
            file_path: Path to a local file to attach
            url: URL to attach as a linked URL
            title: Optional title for the attachment
        """
        zot = get_zotero_client()

        if file_path:
            path = Path(file_path).expanduser()
            if not path.exists():
                return _err(f"File not found: {file_path}")

            result = zot.attachment_both(
                [(path.name, str(path))],
                parentid=item_key,
            )
            return _ok({
                "parent_key": item_key,
                "filename": path.name,
                "success": bool(result.get("success")),
            })

        if url:
            template = zot.item_template("attachment", "linked_url")
            template["url"] = url
            template["title"] = title or url
            template["parentItem"] = item_key

            result = zot.create_items([template])
            if result.get("success"):
                att_key = next(iter(result["success"].values()))
                return _ok({"attachment_key": att_key, "parent_key": item_key})
            return _err(str(result))

        return _err("Either file_path or url must be provided")

    @mcp.tool()
    def zotero_read_attachment(attachment_key: str) -> dict[str, Any]:
        """Get information about a Zotero attachment.

        Args:
            attachment_key: The 8-character attachment item key
        """
        zot = get_zotero_client()
        item = zot.item(attachment_key)
        data = item.get("data", {})

        return _ok({
            "key": attachment_key,
            "title": data.get("title", ""),
            "content_type": data.get("contentType", ""),
            "filename": data.get("filename", ""),
            "url": data.get("url", ""),
            "md5": data.get("md5", ""),
            "mtime": data.get("mtime", ""),
            "file_size": data.get("fileSize", 0),
            "link_mode": data.get("linkMode", ""),
        })
