"""Item CRUD tools for Zotero."""

from __future__ import annotations

import logging
import re
from typing import Any

import requests

from zotero_api_mcp.client import get_zotero_client

logger = logging.getLogger(__name__)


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
            timeout=15,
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
            creators.append({"creatorType": "author", "firstName": given, "lastName": family})
        elif name := author.get("name", ""):
            creators.append({"creatorType": "author", "name": name})

    item_type = "journalArticle"
    cr_type = cr.get("type", "")
    if cr_type in ("book", "monograph"):
        item_type = "book"
    elif cr_type in ("book-chapter", "book-part"):
        item_type = "bookSection"
    elif cr_type in ("proceedings", "proceedings-article"):
        item_type = "conferencePaper"

    return {
        "itemType": item_type,
        "title": cr.get("title", [""])[0] if cr.get("title") else "",
        "creators": creators,
        "abstractNote": cr.get("abstract", ""),
        "DOI": cr.get("DOI", ""),
        "url": cr.get("URL", ""),
        "date": str(cr.get("published-print", {}).get("date-parts", [[None]])[0][0] or ""),
        "publicationTitle": cr.get("container-title", [""])[0] if cr.get("container-title") else "",
        "volume": cr.get("volume", ""),
        "issue": cr.get("issue", ""),
        "pages": cr.get("page", ""),
        "publisher": cr.get("publisher", ""),
        "ISSN": cr.get("ISSN", [""])[0] if cr.get("ISSN") else "",
    }


def register_item_tools(mcp) -> None:
    """Register all item CRUD tools with the MCP app."""

    @mcp.tool()
    def zotero_add_by_doi(doi: str, collection_key: str = "") -> dict[str, Any]:
        """Add a paper to Zotero by its DOI. Fetches metadata from CrossRef.

        Args:
            doi: The DOI of the paper (e.g. '10.1038/nature12373')
            collection_key: Optional collection key to add the item to
        """
        normalized = _normalize_doi(doi)
        if not normalized:
            return {"success": False, "error": f"Invalid DOI: {doi}"}

        # Check if already in library
        zot = get_zotero_client()
        existing = zot.items(q=normalized, qmode="everything", limit=5)
        for item in existing:
            if item.get("data", {}).get("DOI", "").lower() == normalized.lower():
                return {
                    "success": False,
                    "error": f"DOI already exists in library: {item.get('key')}",
                    "existing_key": item.get("key"),
                }

        # Fetch metadata from CrossRef
        cr_data = _fetch_crossref(normalized)
        if not cr_data:
            return {"success": False, "error": f"Could not fetch metadata for DOI: {normalized}"}

        template = _crossref_to_zotero(cr_data)

        # Create the item
        result = zot.create_items([template])
        if not result.get("success"):
            return {"success": False, "error": f"Failed to create item: {result}"}

        created_key = next(iter(result.get("success", {}).values()), None)

        # Add to collection if specified
        if collection_key and created_key:
            try:
                zot.addto_collection(collection_key, created_key)
            except Exception:
                logger.warning("Failed to add item %s to collection %s", created_key, collection_key, exc_info=True)

        return {
            "success": True,
            "item_key": created_key,
            "title": template.get("title", ""),
            "doi": normalized,
        }

    @mcp.tool()
    def zotero_add_by_arxiv(arxiv_id: str, collection_key: str = "") -> dict[str, Any]:
        """Add a paper to Zotero by its arXiv ID.

        Args:
            arxiv_id: The arXiv ID (e.g. '2301.12345' or 'arxiv:2301.12345')
            collection_key: Optional collection key to add the item to
        """
        # Normalize arXiv ID
        aid = arxiv_id.strip()
        if aid.lower().startswith("arxiv:"):
            aid = aid[6:]
        if aid.lower().startswith("http"):
            m = re.search(r"arxiv\.org/(?:abs|pdf)/([0-9]+\.[0-9]+(?:v\d+)?)", aid, re.IGNORECASE)
            if m:
                aid = m.group(1)

        # Fetch from arXiv API
        try:
            resp = requests.get(
                f"https://export.arxiv.org/api/query?id_list={aid}&max_results=1",
                timeout=15,
            )
        except Exception as e:
            return {"success": False, "error": f"arXiv API request failed: {e}"}

        if resp.status_code != 200:
            return {"success": False, "error": f"arXiv API returned {resp.status_code}"}

        # Parse arXiv XML response (simple extraction)
        import xml.etree.ElementTree as ET
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        root = ET.fromstring(resp.text)
        entry = root.find("atom:entry", ns)
        if entry is None:
            return {"success": False, "error": f"No arXiv entry found for: {aid}"}

        title_el = entry.find("atom:title", ns)
        title = title_el.text.strip() if title_el is not None and title_el.text else ""

        summary_el = entry.find("atom:summary", ns)
        abstract = summary_el.text.strip() if summary_el is not None and summary_el.text else ""

        # Extract authors
        creators = []
        for author in entry.findall("atom:author", ns):
            name_el = author.find("atom:name", ns)
            if name_el is not None and name_el.text:
                parts = name_el.text.strip().rsplit(" ", 1)
                if len(parts) == 2:
                    creators.append({"creatorType": "author", "firstName": parts[0], "lastName": parts[1]})
                else:
                    creators.append({"creatorType": "author", "name": name_el.text.strip()})

        # Extract date
        published_el = entry.find("atom:published", ns)
        year = published_el.text[:4] if published_el is not None and published_el.text else ""

        template = {
            "itemType": "journalArticle",
            "title": title,
            "creators": creators,
            "abstractNote": abstract,
            "url": f"https://arxiv.org/abs/{aid}",
            "date": year,
            "extra": f"arXiv: {aid}",
        }

        zot = get_zotero_client()
        result = zot.create_items([template])
        if not result.get("success"):
            return {"success": False, "error": f"Failed to create item: {result}"}

        created_key = next(iter(result.get("success", {}).values()), None)

        if collection_key and created_key:
            try:
                zot.addto_collection(collection_key, created_key)
            except Exception:
                logger.warning("Failed to add item %s to collection %s", created_key, collection_key, exc_info=True)

        return {
            "success": True,
            "item_key": created_key,
            "title": title,
            "arxiv_id": aid,
        }

    @mcp.tool()
    def zotero_add_by_isbn(isbn: str, collection_key: str = "") -> dict[str, Any]:
        """Add a book to Zotero by its ISBN.

        Args:
            isbn: The ISBN (10 or 13 digits)
            collection_key: Optional collection key to add the item to
        """
        # Normalize ISBN
        digits = re.sub(r"[\s\-]", "", isbn.strip())
        if digits.lower().startswith("isbn:"):
            digits = digits[5:]

        if not re.match(r"^\d{9}[\dXx]$", digits) and not re.match(r"^97[89]\d{10}$", digits):
            return {"success": False, "error": f"Invalid ISBN: {isbn}"}

        # Fetch from OpenLibrary
        try:
            resp = requests.get(
                f"https://openlibrary.org/isbn/{digits}.json",
                timeout=15,
            )
        except Exception as e:
            return {"success": False, "error": f"OpenLibrary request failed: {e}"}

        if resp.status_code != 200:
            return {"success": False, "error": f"ISBN not found: {digits}"}

        data = resp.json()
        title = data.get("title", "")

        # Fetch authors
        creators = []
        for author_ref in data.get("authors", []):
            author_key = ""
            try:
                author_key = author_ref.get("key", "")
                if author_key:
                    ar = requests.get(f"https://openlibrary.org{author_key}.json", timeout=10)
                    if ar.status_code == 200:
                        ad = ar.json()
                        name = ad.get("name", "")
                        parts = name.rsplit(" ", 1)
                        if len(parts) == 2:
                            creators.append({"creatorType": "author", "firstName": parts[0], "lastName": parts[1]})
                        else:
                            creators.append({"creatorType": "author", "name": name})
            except Exception:
                logger.warning("Failed to fetch author %s from OpenLibrary", author_key, exc_info=True)

        template = {
            "itemType": "book",
            "title": title,
            "creators": creators,
            "ISBN": digits,
            "date": str(data.get("publish_date", "")),
            "publisher": data.get("publishers", [""])[0] if data.get("publishers") else "",
            "numPages": str(data.get("number_of_pages", "")),
        }

        zot = get_zotero_client()
        result = zot.create_items([template])
        if not result.get("success"):
            return {"success": False, "error": f"Failed to create item: {result}"}

        created_key = next(iter(result.get("success", {}).values()), None)

        if collection_key and created_key:
            try:
                zot.addto_collection(collection_key, created_key)
            except Exception:
                pass

        return {
            "success": True,
            "item_key": created_key,
            "title": title,
            "isbn": digits,
        }

    @mcp.tool()
    def zotero_update_item(item_key: str, title: str = "", abstract: str = "", date: str = "", extra: str = "") -> dict[str, Any]:
        """Update metadata for an existing Zotero item.

        Args:
            item_key: The 8-character Zotero item key
            title: New title (leave empty to keep current)
            abstract: New abstract (leave empty to keep current)
            date: New date (leave empty to keep current)
            extra: New extra field content (leave empty to keep current)
        """
        zot = get_zotero_client()
        item = zot.item(item_key)

        if title:
            item["data"]["title"] = title
        if abstract:
            item["data"]["abstractNote"] = abstract
        if date:
            item["data"]["date"] = date
        if extra:
            item["data"]["extra"] = extra

        result = zot.update_item(item)
        updated = []
        if title:
            updated.append("title")
        if abstract:
            updated.append("abstract")
        if date:
            updated.append("date")
        if extra:
            updated.append("extra")
        return {
            "success": bool(result),
            "item_key": item_key,
            "updated_fields": updated,
        }

    @mcp.tool()
    def zotero_delete_items(item_keys: list[str]) -> dict[str, Any]:
        """Move items to the Zotero trash.

        Args:
            item_keys: List of 8-character Zotero item keys to delete
        """
        zot = get_zotero_client()
        deleted = []
        failed = []

        for key in item_keys:
            try:
                zot.delete_item(zot.item(key))
                deleted.append(key)
            except Exception as e:
                failed.append({"key": key, "error": str(e)})

        return {
            "success": len(failed) == 0,
            "deleted": deleted,
            "failed": failed,
        }
