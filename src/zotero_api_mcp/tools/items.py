"""Item CRUD tools for Zotero."""

from __future__ import annotations

import logging
import re
from typing import Any, Callable

import defusedxml.ElementTree as ET
import requests
from fastmcp import FastMCP
from pyzotero import zotero as zotero_mod

from zotero_api_mcp.client import get_zotero_client
from zotero_api_mcp.constants import ItemType, _err, _ok, is_valid_key
from zotero_api_mcp.models import CollectionParams

logger = logging.getLogger(__name__)

_REQUEST_TIMEOUT = 15


def _normalize_doi(doi: str) -> str:
    """Normalize a DOI string."""
    doi = doi.strip()
    doi = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", doi, flags=re.IGNORECASE)
    doi = re.sub(r"^doi:\s*", "", doi, flags=re.IGNORECASE)
    if re.match(r"^10\.\d{4,}/.+$", doi):
        return doi
    return ""


def _fetch_crossref(doi: str) -> dict[str, Any] | None:
    """Fetch metadata from CrossRef for a DOI."""
    try:
        resp = requests.get(
            f"https://api.crossref.org/works/{doi}",
            headers={"Accept": "application/json"},
            timeout=_REQUEST_TIMEOUT,
        )
        if resp.status_code == 200:
            return resp.json().get("message", {})
    except Exception:
        logger.warning("CrossRef fetch failed for DOI: %s", doi, exc_info=True)
    return None


def _crossref_to_zotero(cr: dict) -> dict[str, Any]:
    """Convert CrossRef metadata to a Zotero item template."""
    creators = []
    for author in cr.get("author", []):
        given = author.get("given", "")
        family = author.get("family", "")
        if given or family:
            creators.append(
                {"creatorType": "author", "firstName": given, "lastName": family}
            )
        elif name := author.get("name", ""):
            creators.append({"creatorType": "author", "name": name})

    item_type = ItemType.JOURNAL_ARTICLE
    cr_type = cr.get("type", "")
    if cr_type in ("book", "monograph"):
        item_type = ItemType.BOOK
    elif cr_type in ("book-chapter", "book-part"):
        item_type = ItemType.BOOK_SECTION
    elif cr_type in ("proceedings", "proceedings-article"):
        item_type = ItemType.CONFERENCE_PAPER

    # Parse full date from CrossRef created timestamp (YYYY-MM-DD)
    date_str = ""
    created = cr.get("created", {})
    date_parts = created.get("date-parts", [[None]])[0]
    if len(date_parts) >= 3:
        date_str = f"{date_parts[0]:04d}-{date_parts[1]:02d}-{date_parts[2]:02d}"
    elif len(date_parts) >= 2:
        date_str = f"{date_parts[0]:04d}-{date_parts[1]:02d}"
    elif date_parts and date_parts[0]:
        date_str = str(date_parts[0])

    return {
        "itemType": item_type,
        "title": cr.get("title", [""])[0] if cr.get("title") else "",
        "creators": creators,
        "abstractNote": cr.get("abstract", ""),
        "DOI": cr.get("DOI", ""),
        "url": cr.get("URL", ""),
        "date": date_str,
        "publicationTitle": (
            cr.get("container-title", [""])[0] if cr.get("container-title") else ""
        ),
        "volume": cr.get("volume", ""),
        "issue": cr.get("issue", ""),
        "pages": cr.get("page", ""),
        "publisher": cr.get("publisher", ""),
        "ISSN": cr.get("ISSN", [""])[0] if cr.get("ISSN") else "",
    }


def _create_item(zot: zotero_mod.Zotero, template: dict) -> dict:
    """Create an item via pyzotero and return _ok/_err response."""
    try:
        result = zot.create_items([template])
        if not result.get("success"):
            logger.error("Failed to create item: %s", result)
            return _err(f"Failed to create item: {result}")
        created_key = next(iter(result.get("success", {}).values()), None)
        logger.info("Successfully created item: %s", created_key)
        return _ok({"item_key": created_key})
    except Exception as e:
        logger.error("Error creating item: %s", str(e), exc_info=True)
        return _err(f"Error creating item: {e}")


def _add_to_collection(
    zot: zotero_mod.Zotero, item_key: str, collection_key: str
) -> None:
    """Add an item to a collection, logging failures."""
    try:
        zot.addto_collection(collection_key, item_key)
    except Exception:
        logger.warning(
            "Failed to add item %s to collection %s",
            item_key,
            collection_key,
            exc_info=True,
        )


def _batch_operation(
    zot: zotero_mod.Zotero,
    items: list[str],
    op: Callable[[str], None],
    label: str,
) -> dict:
    """Run a batch operation with consistent error handling."""
    succeeded = []
    failed = []
    for key in items:
        try:
            op(key)
            succeeded.append(key)
            logger.debug("Successfully %s item: %s", label, key)
        except Exception as e:
            error_msg = str(e)
            logger.warning("Failed to %s item %s: %s", label, key, error_msg)
            failed.append({"key": key, "error": error_msg})

    result = _ok(
        {
            label: succeeded,
            "failed": failed,
            "success": len(failed) == 0,
        }
    )

    if failed:
        logger.error(
            "Batch operation completed with %d failures out of %d",
            len(failed),
            len(items),
        )

    return result


def register_item_tools(mcp: FastMCP) -> None:
    """Register all item CRUD tools with the MCP app."""

    @mcp.tool()
    def zotero_add_by_doi(doi: str, collection_key: str = "") -> dict[str, Any]:
        """Add a paper to Zotero by its DOI. Fetches metadata from CrossRef.

        Args:
            doi: The DOI of the paper (e.g. '10.1038/nature12373')
            collection_key: Optional collection key to add the item to

        Returns:
            Dict with 'item_key', 'title', and 'doi'

        Example:
            >>> zotero_add_by_doi("10.1038/nature12373")
            >>> zotero_add_by_doi("10.1038/nature12373", collection_key="ABC12345")
        """
        normalized = _normalize_doi(doi)
        if not normalized:
            return _err(f"Invalid DOI: {doi}")

        # Check if already in library
        zot = get_zotero_client()
        existing = zot.items(q=normalized, qmode="everything", limit=5)
        for item in existing:
            if item.get("data", {}).get("DOI", "").lower() == normalized.lower():
                return _err(
                    f"DOI already exists in library: {item.get('key')}",
                )

        # Fetch metadata from CrossRef
        cr_data = _fetch_crossref(normalized)
        if not cr_data:
            return _err(f"Could not fetch metadata for DOI: {normalized}")

        template = _crossref_to_zotero(cr_data)

        # Create the item
        result = _create_item(zot, template)
        if result["status"] == "error":
            return result

        created_key = result["item_key"]

        # Add to collection if specified
        if collection_key and created_key:
            if not is_valid_key(collection_key):
                logger.warning("Invalid collection key: %s", collection_key)
                return _err(f"Invalid collection key: {collection_key}")
            _add_to_collection(zot, created_key, collection_key)

        return _ok(
            {
                "item_key": created_key,
                "title": template.get("title", ""),
                "doi": normalized,
            }
        )

    @mcp.tool()
    def zotero_add_by_arxiv(arxiv_id: str, collection_key: str = "") -> dict[str, Any]:
        """Add a paper to Zotero by its arXiv ID.

        Args:
            arxiv_id: The arXiv ID (e.g. '2301.12345' or 'arxiv:2301.12345')
            collection_key: Optional collection key to add the item to

        Returns:
            Dict with 'item_key', 'title', and 'arxiv_id'

        Example:
            >>> zotero_add_by_arxiv("2301.12345")
            >>> zotero_add_by_arxiv("arxiv:2301.12345", collection_key="ABC12345")
        """
        # Normalize arXiv ID
        aid = arxiv_id.strip()
        if aid.lower().startswith("arxiv:"):
            aid = aid[6:]
        if aid.lower().startswith("http"):
            m = re.search(
                r"arxiv\.org/(?:abs|pdf)/([0-9]+\.[0-9]+(?:v\d+)?)", aid, re.IGNORECASE
            )
            if m:
                aid = m.group(1)

        # Check if already in library (search by arXiv ID in extra field)
        zot = get_zotero_client()
        existing = zot.items(q=aid, qmode="everything", limit=5)
        for item in existing:
            extra = item.get("data", {}).get("extra", "")
            if f"arXiv: {aid}" in extra:
                return _err(
                    f"arXiv ID already exists in library: {item.get('key')}",
                )

        # Fetch from arXiv API
        try:
            resp = requests.get(
                f"https://export.arxiv.org/api/query?id_list={aid}&max_results=1",
                timeout=_REQUEST_TIMEOUT,
            )
        except Exception as e:
            return _err(f"arXiv API request failed: {e}")

        if resp.status_code != 200:
            return _err(f"arXiv API returned {resp.status_code}")

        # Parse arXiv XML response using defusedxml
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        root = ET.fromstring(resp.text)
        entry = root.find("atom:entry", ns)
        if entry is None:
            return _err(f"No arXiv entry found for: {aid}")

        title_el = entry.find("atom:title", ns)
        title = title_el.text.strip() if title_el is not None and title_el.text else ""

        summary_el = entry.find("atom:summary", ns)
        abstract = (
            summary_el.text.strip()
            if summary_el is not None and summary_el.text
            else ""
        )

        # Extract authors
        creators = []
        for author in entry.findall("atom:author", ns):
            name_el = author.find("atom:name", ns)
            if name_el is not None and name_el.text:
                parts = name_el.text.strip().rsplit(" ", 1)
                if len(parts) == 2:
                    creators.append(
                        {
                            "creatorType": "author",
                            "firstName": parts[0],
                            "lastName": parts[1],
                        }
                    )
                else:
                    creators.append(
                        {"creatorType": "author", "name": name_el.text.strip()}
                    )

        # Extract date
        published_el = entry.find("atom:published", ns)
        year = (
            published_el.text[:4]
            if published_el is not None and published_el.text
            else ""
        )

        template = {
            "itemType": ItemType.JOURNAL_ARTICLE,
            "title": title,
            "creators": creators,
            "abstractNote": abstract,
            "url": f"https://arxiv.org/abs/{aid}",
            "date": year,
            "extra": f"arXiv: {aid}",
        }

        result = _create_item(zot, template)
        if result["status"] == "error":
            return result

        created_key = result["item_key"]

        if collection_key and created_key:
            if not is_valid_key(collection_key):
                logger.warning("Invalid collection key: %s", collection_key)
                return _err(f"Invalid collection key: {collection_key}")
            _add_to_collection(zot, created_key, collection_key)

        return _ok(
            {
                "item_key": created_key,
                "title": title,
                "arxiv_id": aid,
            }
        )

    @mcp.tool()
    def zotero_add_by_isbn(isbn: str, collection_key: str = "") -> dict[str, Any]:
        """Add a book to Zotero by its ISBN.

        Args:
            isbn: The ISBN (10 or 13 digits)
            collection_key: Optional collection key to add the item to

        Returns:
            Dict with 'item_key', 'title', and 'isbn'

        Example:
            >>> zotero_add_by_isbn("9780134685991")
            >>> zotero_add_by_isbn("978-0-13-468599-1", collection_key="ABC12345")
        """
        # Normalize ISBN
        digits = re.sub(r"[\s\-]", "", isbn.strip())
        if digits.lower().startswith("isbn:"):
            digits = digits[5:]

        if not re.match(r"^\d{9}[\dXx]$", digits) and not re.match(
            r"^97[89]\d{10}$", digits
        ):
            return _err(f"Invalid ISBN: {isbn}")

        # Fetch from OpenLibrary
        try:
            resp = requests.get(
                f"https://openlibrary.org/isbn/{digits}.json",
                timeout=_REQUEST_TIMEOUT,
            )
        except Exception as e:
            return _err(f"OpenLibrary request failed: {e}")

        if resp.status_code != 200:
            return _err(f"ISBN not found: {digits}")

        data = resp.json()
        title = data.get("title", "")

        # Fetch authors
        creators = []
        for author_ref in data.get("authors", []):
            author_key = ""
            try:
                author_key = author_ref.get("key", "")
                if author_key:
                    ar = requests.get(
                        f"https://openlibrary.org{author_key}.json",
                        timeout=_REQUEST_TIMEOUT,
                    )
                    if ar.status_code == 200:
                        ad = ar.json()
                        name = ad.get("name", "")
                        parts = name.rsplit(" ", 1)
                        if len(parts) == 2:
                            creators.append(
                                {
                                    "creatorType": "author",
                                    "firstName": parts[0],
                                    "lastName": parts[1],
                                }
                            )
                        else:
                            creators.append({"creatorType": "author", "name": name})
            except Exception:
                logger.warning(
                    "Failed to fetch author %s from OpenLibrary",
                    author_key,
                    exc_info=True,
                )

        template = {
            "itemType": ItemType.BOOK,
            "title": title,
            "creators": creators,
            "ISBN": digits,
            "date": str(data.get("publish_date", "")),
            "publisher": (
                data.get("publishers", [""])[0] if data.get("publishers") else ""
            ),
            "numPages": str(data.get("number_of_pages", "")),
        }

        zot = get_zotero_client()
        result = _create_item(zot, template)
        if result["status"] == "error":
            return result

        created_key = result["item_key"]

        if collection_key and created_key:
            if not is_valid_key(collection_key):
                logger.warning("Invalid collection key: %s", collection_key)
                return _err(f"Invalid collection key: {collection_key}")
            _add_to_collection(zot, created_key, collection_key)

        return _ok(
            {
                "item_key": created_key,
                "title": title,
                "isbn": digits,
            }
        )

    @mcp.tool()
    def zotero_update_item(
        item_key: str,
        title: str = "",
        abstract: str = "",
        date: str = "",
        extra: str = "",
    ) -> dict[str, Any]:
        """Update metadata for an existing Zotero item.

        Args:
            item_key: The 8-character Zotero item key
            title: New title (leave empty to keep current)
            abstract: New abstract (leave empty to keep current)
            date: New date (leave empty to keep current)
            extra: New extra field content (leave empty to keep current)
        """
        if not is_valid_key(item_key):
            return _err(f"Invalid item key: {item_key}")

        zot = get_zotero_client()
        item = zot.item(item_key)

        # Copy to avoid mutating pyzotero's internal dict
        item_copy = dict(item)
        data = dict(item_copy.get("data", {}))
        item_copy["data"] = data

        updated = []
        if title:
            data["title"] = title
            updated.append("title")
        if abstract:
            data["abstractNote"] = abstract
            updated.append("abstract")
        if date:
            data["date"] = date
            updated.append("date")
        if extra:
            data["extra"] = extra
            updated.append("extra")

        result = zot.update_item(item_copy)
        return _ok(
            {
                "item_key": item_key,
                "updated_fields": updated,
                "success": bool(result),
            }
        )

    @mcp.tool()
    def zotero_delete_items(item_keys: list[str]) -> dict[str, Any]:
        """Move items to the Zotero trash.

        Args:
            item_keys: List of 8-character Zotero item keys to delete
        """
        zot = get_zotero_client()

        def _delete_one(key: str) -> None:
            zot.delete_item(zot.item(key))

        return _batch_operation(zot, item_keys, _delete_one, "deleted")
