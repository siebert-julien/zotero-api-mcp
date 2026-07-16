"""Zotero client wrapper supporting both web and local API modes."""

from __future__ import annotations

import logging
import threading
from typing import Any

from pyzotero import zotero

from zotero_api_mcp.config import Config, get_config

logger = logging.getLogger(__name__)

# Serialize API calls to avoid rate-limiting and concurrent write issues
_api_lock = threading.RLock()


def get_web_client(config: Config) -> zotero.Zotero:
    """Create a Zotero client for the web API."""
    if not config.api_key or not config.library_id:
        raise ValueError(
            "ZOTERO_API_KEY and ZOTERO_LIBRARY_ID are required for web API mode. "
            "Run 'zotero-api-mcp setup' to configure."
        )
    return zotero.Zotero(
        library_id=config.library_id,
        library_type=config.library_type,
        api_key=config.api_key,
    )


def get_local_client() -> zotero.Zotero:
    """Create a Zotero client for the local API."""
    return zotero.Zotero(
        library_id="0",  # Local API ignores this
        library_type="user",
        local=True,
    )


def get_zotero_client() -> zotero.Zotero:
    """Get the appropriate Zotero client based on configuration."""
    config = get_config()
    if config.local_mode:
        return get_local_client()
    return get_web_client(config)


def paginate(zot: zotero.Zotero, method_name: str, *args, max_items: int | None = None, **kwargs) -> list[dict[str, Any]]:
    """Fetch all results from a pyzotero method using manual pagination.

    Avoids zot.everything() which can cause issues in MCP contexts.
    """
    method = getattr(zot, method_name)
    items: list[dict[str, Any]] = []
    start = 0
    page_size = 100

    with _api_lock:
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
        zot = get_zotero_client()
        with _api_lock:
            items = zot.items(limit=1)
        return {
            "connected": True,
            "mode": "local" if get_config().local_mode else "web",
            "item_count": len(items),
        }
    except Exception as e:
        return {
            "connected": False,
            "mode": "local" if get_config().local_mode else "web",
            "error": str(e),
        }
