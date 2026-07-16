"""Zotero client wrapper supporting both web and local API modes."""

from __future__ import annotations

import logging
from typing import Any

from pyzotero import zotero

from zotero_api_mcp.config import Settings

logger = logging.getLogger(__name__)


def get_web_client(settings: Settings) -> zotero.Zotero:
    """Create a Zotero client for the web API."""
    api_key = settings.api_key.get_secret_value()
    if not api_key or not settings.library_id:
        raise ValueError(
            "ZOTERO_API_KEY and ZOTERO_LIBRARY_ID are required for web API mode. "
            "Run 'zotero-api-mcp setup' to configure."
        )
    return zotero.Zotero(
        library_id=settings.library_id,
        library_type=settings.library_type,
        api_key=api_key,
    )


def get_local_client() -> zotero.Zotero:
    """Create a Zotero client for the local API.

    The local API (localhost:23119) is read-only — only GET requests are
    supported. Write operations (create/update/delete) require the web API.
    See: https://www.zotero.org/support/dev/web_api/v3/local_api

    User ID "0" is the documented alias for the logged-in local user.
    """
    return zotero.Zotero(
        library_id="0",
        library_type="user",
        local=True,
    )


def get_zotero_client() -> zotero.Zotero:
    """Get the appropriate Zotero client based on configuration."""
    settings = Settings()
    if settings.local_mode:
        return get_local_client()
    return get_web_client(settings)


def paginate(zot: zotero.Zotero, method_name: str, *args, max_items: int | None = None, **kwargs) -> list[dict[str, Any]]:
    """Fetch all results from a pyzotero method using manual pagination.

    Avoids zot.everything() which can cause issues in MCP contexts.
    """
    method = getattr(zot, method_name)
    items: list[dict[str, Any]] = []
    start = 0
    page_size = 100

    while True:
        batch = method(*args, start=start, limit=page_size, **kwargs)
        if not batch:
            break
        items.extend(batch)
        if len(batch) < page_size:
            break
        start += page_size
        if max_items and len(items) >= max_items:
            items = items[:max_items]
            break

    return items


def check_connection() -> dict[str, Any]:
    """Check if the Zotero connection is working."""
    try:
        settings = Settings()
        zot = get_zotero_client()
        items = zot.items(limit=1)
        return {
            "connected": True,
            "mode": "local" if settings.local_mode else "web",
            "item_count": len(items),
        }
    except Exception as e:
        settings = Settings()
        return {
            "connected": False,
            "mode": "local" if settings.local_mode else "web",
            "error": str(e),
        }
