"""Zotero client wrapper supporting both web and local API modes."""

from __future__ import annotations

import logging
from typing import Any

from pyzotero import zotero
from requests.exceptions import RequestException
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from zotero_api_mcp.config import Settings
from zotero_api_mcp.constants import (
    ZoteroAPIError,
    DEFAULT_PAGE_SIZE,
    MAX_RETRY_ATTEMPTS,
    RETRY_WAIT_MIN,
    RETRY_WAIT_MAX,
)

logger = logging.getLogger(__name__)


def get_web_client(
    settings: Settings,
    library_id: str | None = None,
    library_type: str | None = None,
) -> zotero.Zotero:
    """Create a Zotero client for the web API.

    Args:
        settings: Configuration settings with API key and defaults.
        library_id: Override the default library ID (user or group ID).
        library_type: Override the default library type ("user" or "group").

    Note: API key is accessed once and never logged.
    """
    try:
        api_key = settings.api_key.get_secret_value()
        effective_id = library_id or settings.library_id
        effective_type = library_type or settings.library_type

        if not api_key or not effective_id:
            logger.error("Missing required credentials for web API")
            raise ValueError(
                "ZOTERO_API_KEY and ZOTERO_LIBRARY_ID are required for web API mode. "
                "Run 'zotero-api-mcp setup' to configure."
            )
        logger.debug(
            "Creating web API client for library %s (type=%s)",
            effective_id,
            effective_type,
        )
        return zotero.Zotero(
            library_id=effective_id,
            library_type=effective_type,
            api_key=api_key,
        )
    except Exception as e:
        # Log error without exposing sensitive data
        logger.error("Failed to create web client: %s", type(e).__name__)
        raise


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


def get_zotero_client(
    library_id: str | None = None,
    library_type: str | None = None,
) -> zotero.Zotero:
    """Get the appropriate Zotero client based on configuration.

    Args:
        library_id: Override the default library ID (user or group ID).
                    When None or empty, uses ZOTERO_LIBRARY_ID from config.
        library_type: Override the default library type ("user" or "group").
                      When None or empty, uses ZOTERO_LIBRARY_TYPE from config.

    In local mode, overrides are ignored — the local API only supports
    the logged-in user's library.
    """
    settings = Settings()
    if settings.local_mode:
        if library_id or library_type:
            logger.warning(
                "Library overrides ignored in local mode (library_id=%s, library_type=%s)",
                library_id,
                library_type,
            )
        return get_local_client()
    return get_web_client(settings, library_id=library_id, library_type=library_type)


@retry(
    retry=retry_if_exception_type((RequestException, ConnectionError, ZoteroAPIError)),
    stop=stop_after_attempt(MAX_RETRY_ATTEMPTS),
    wait=wait_exponential(multiplier=1, min=RETRY_WAIT_MIN, max=RETRY_WAIT_MAX),
    reraise=True,
)
def paginate(
    zot: zotero.Zotero, method_name: str, *args, max_items: int | None = None, **kwargs
) -> list[dict[str, Any]]:
    """Fetch all results from a pyzotero method using manual pagination.

    Avoids zot.everything() which can cause issues in MCP contexts.

    Args:
        zot: Zotero client instance
        method_name: Name of the pyzotero method to call
        *args: Positional arguments to pass to the method
        max_items: Maximum number of items to fetch (None for unlimited)
        **kwargs: Keyword arguments to pass to the method

    Returns:
        List of Zotero items

    Raises:
        ZoteroAPIError: If the API request fails after retries
    """
    try:
        method = getattr(zot, method_name)
        items: list[dict[str, Any]] = []
        start = 0
        page_size = DEFAULT_PAGE_SIZE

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
    except Exception as e:
        logger.error(
            "Pagination failed for method %s: %s", method_name, str(e), exc_info=True
        )
        raise ZoteroAPIError(f"Failed to fetch items via {method_name}: {e}") from e


def check_connection() -> dict[str, Any]:
    """Check if the Zotero connection is working."""
    settings = Settings()
    try:
        zot = get_zotero_client()
        items = zot.items(limit=1)
        return {
            "connected": True,
            "mode": "local" if settings.local_mode else "web",
            "item_count": len(items),
        }
    except Exception as e:
        return {
            "connected": False,
            "mode": "local" if settings.local_mode else "web",
            "error": str(e),
        }
