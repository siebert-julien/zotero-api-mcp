"""Integration tests — require a running Zotero instance.

For read-only tests: set ZOTERO_LOCAL=true (local API, read-only).
For full E2E (write) tests: set ZOTERO_API_KEY and ZOTERO_LIBRARY_ID (web API).

Tests are skipped if Zotero is not reachable.
"""

from __future__ import annotations

import pytest
from pyzotero import zotero

from zotero_api_mcp.client import get_zotero_client
from zotero_api_mcp.config import Settings
from zotero_api_mcp.tools.collections import register_collection_tools
from zotero_api_mcp.tools.items import register_item_tools
from zotero_api_mcp.tools.search import register_search_tools

from tests.conftest import MockMCP

# ── Helpers ─────────────────────────────────────────────────────────────────

TEST_COLLECTION_NAME = "MCP Test"
ARXIV_ID = "2211.11482"
EXPECTED_TITLE = (
    "Applications of statistical causal inference in software engineering"
)


def _zotero_reachable() -> bool:
    """Check if Zotero is reachable (local or web)."""
    try:
        settings = Settings()
        if settings.local_mode:
            z = zotero.Zotero(library_id="0", library_type="user", local=True)
        else:
            z = zotero.Zotero(
                library_id=settings.library_id,
                library_type=settings.library_type,
                api_key=settings.api_key.get_secret_value(),
            )
        z.items(limit=1)
        return True
    except Exception:
        return False


def _is_local_mode() -> bool:
    return Settings().local_mode


def _cleanup(zot: zotero.Zotero, item_key: str, collection_key: str) -> None:
    """Remove test item and collection (web API only)."""
    try:
        zot.delete_item(zot.item(item_key))
    except Exception:
        pass
    if collection_key:
        try:
            zot.delete_collection(zot.collection(collection_key))
        except Exception:
            pass


# ── Tool registry ───────────────────────────────────────────────────────────

_mcp = MockMCP()
register_search_tools(_mcp)
register_item_tools(_mcp)
register_collection_tools(_mcp)

# Expose tool functions for direct calling in tests
zotero_add_by_arxiv = _mcp.tools["zotero_add_by_arxiv"]
zotero_create_collection = _mcp.tools["zotero_create_collection"]
zotero_add_to_collection = _mcp.tools["zotero_add_to_collection"]
zotero_search_items = _mcp.tools["zotero_search_items"]
zotero_get_item = _mcp.tools["zotero_get_item"]
zotero_get_groups = _mcp.tools["zotero_get_groups"]


# ── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture
def zot():
    """Get a Zotero client, skip if not reachable."""
    if not _zotero_reachable():
        pytest.skip("Zotero not reachable — is it running?")
    return get_zotero_client()


@pytest.fixture
def require_write():
    """Skip test if running in local (read-only) mode."""
    if _is_local_mode():
        pytest.skip("Write operations require web API (ZOTERO_API_KEY + ZOTERO_LIBRARY_ID)")


# ── Read-only tests (work with local API) ───────────────────────────────────

def test_search_existing_item(zot):
    """Search should return results from an existing library."""
    result = zotero_search_items(query="graph")
    assert result["status"] == "ok"
    assert isinstance(result["results"], list)
    assert result["total"] > 0


def test_get_item_exists(zot):
    """Get an existing item by key."""
    # First, find any item
    items = zot.items(limit=1)
    assert len(items) > 0, "Library must have at least one item"
    key = items[0]["key"]

    result = zotero_get_item(key)
    assert result["status"] == "ok"
    assert "item" in result
    assert result["item"]["key"] == key
    assert "title" in result["item"]


def test_get_item_not_found(zot):
    """Get a non-existent item raises ResourceNotFoundError."""
    from pyzotero.errors import ResourceNotFoundError

    with pytest.raises(ResourceNotFoundError):
        zotero_get_item("ZZZZZZZZ")


def test_search_no_results(zot):
    """Search with nonsense query returns empty results."""
    result = zotero_search_items(query="xyznonexistentquery12345")
    assert result["status"] == "ok"
    assert result["total"] == 0
    assert result["results"] == []


# ── Full E2E tests (require web API) ────────────────────────────────────────

def test_add_by_arxiv_and_collection(zot, require_write):
    """Full E2E: add arXiv paper → create collection → add to collection → verify → cleanup."""
    # 1. Add paper by arXiv ID
    result = zotero_add_by_arxiv(ARXIV_ID)
    assert result["status"] == "ok", f"arXiv add failed: {result}"
    item_key = result["item_key"]
    assert result["title"] == EXPECTED_TITLE
    assert result["arxiv_id"] == ARXIV_ID

    # 2. Create a collection
    coll_result = zotero_create_collection(TEST_COLLECTION_NAME)
    assert coll_result["status"] == "ok", f"Collection create failed: {coll_result}"
    collection_key = coll_result["collection_key"]
    assert coll_result["name"] == TEST_COLLECTION_NAME

    try:
        # 3. Add item to collection
        add_result = zotero_add_to_collection([item_key], collection_key)
        assert add_result["status"] == "ok"
        assert item_key in add_result["added"]

        # 4. Search for the item
        search_result = zotero_search_items(query=EXPECTED_TITLE)
        assert search_result["status"] == "ok"
        keys = [r["key"] for r in search_result["results"]]
        assert item_key in keys

        # 5. Verify item details
        detail = zotero_get_item(item_key)
        assert detail["status"] == "ok"
        item_data = detail["item"]
        assert item_data["title"] == EXPECTED_TITLE
        assert item_data["item_type"] == "journalArticle"
        assert "2211.11482" in item_data.get("extra", "")

    finally:
        _cleanup(zot, item_key, collection_key)


def test_add_by_arxiv_duplicate(zot, require_write):
    """Adding the same arXiv ID twice creates two items (arXiv path has no dedup)."""
    result1 = zotero_add_by_arxiv(ARXIV_ID)
    assert result1["status"] == "ok"
    item_key = result1["item_key"]

    try:
        result2 = zotero_add_by_arxiv(ARXIV_ID)
        assert result2["status"] == "ok"
        try:
            zot.delete_item(zot.item(result2["item_key"]))
        except Exception:
            pass
    finally:
        _cleanup(zot, item_key, "")


# ── Multi-library tests ─────────────────────────────────────────────────────

def _discover_group() -> tuple[str, str] | None:
    """Find a group library with items. Returns (group_id, item_key) or None."""
    if _is_local_mode():
        return None
    try:
        groups_result = zotero_get_groups()
    except Exception:
        return None
    if groups_result["status"] != "ok":
        return None
    for group in groups_result.get("results", []):
        gid = str(group["id"])
        if group.get("items_count", 0) == 0:
            continue
        try:
            search = zotero_search_items(query="", library_id=gid, library_type="group")
        except Exception:
            continue
        if search["status"] == "ok" and search["results"]:
            return gid, search["results"][0]["key"]
    return None


def test_cross_library_query():
    """Query a group library using library_id override.

    Dynamically discovers a group library the API key has access to.
    Skips if no groups are available.
    """
    discovered = _discover_group()
    if discovered is None:
        pytest.skip("No accessible group libraries with items found")

    group_id, _ = discovered
    result = zotero_search_items(
        query="",
        library_id=group_id,
        library_type="group",
    )
    assert result["status"] == "ok"
    assert isinstance(result["results"], list)


def test_cross_library_get_item():
    """Get a specific item from a group library using library_id override."""
    discovered = _discover_group()
    if discovered is None:
        pytest.skip("No accessible group libraries with items found")

    group_id, item_key = discovered
    detail = zotero_get_item(item_key, library_id=group_id, library_type="group")
    assert detail["status"] == "ok"
    assert detail["item"]["key"] == item_key
