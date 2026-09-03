"""Unit tests for helper functions — no Zotero connection needed."""

from __future__ import annotations

import pytest

from zotero_api_mcp.constants import ItemType, _err, _ok, is_valid_key
from zotero_api_mcp.tools.items import _crossref_to_zotero, _normalize_doi
from zotero_api_mcp.tools.search import _format_creators, _format_item


# ── _ok / _err ──────────────────────────────────────────────────────────────

def test_ok_no_data():
    assert _ok() == {"status": "ok"}


def test_ok_with_data():
    assert _ok({"key": "ABC123"}) == {"status": "ok", "key": "ABC123"}


def test_err():
    assert _err("something went wrong") == {
        "status": "error",
        "message": "something went wrong",
    }


# ── is_valid_key ────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "key, expected",
    [
        ("ABC12345", True),
        ("00000000", True),
        ("ZZZZ9999", True),
        ("abc12345", False),   # lowercase
        ("ABC1234", False),    # too short
        ("ABC123456", False),  # too long
        ("ABC-1234", False),   # hyphen
        ("", False),
        ("ABC 1234", False),   # space
    ],
)
def test_is_valid_key(key, expected):
    assert is_valid_key(key) == expected


# ── _normalize_doi ──────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "raw, expected",
    [
        ("10.1038/nature12373", "10.1038/nature12373"),
        ("https://doi.org/10.1038/nature12373", "10.1038/nature12373"),
        ("https://dx.doi.org/10.1038/nature12373", "10.1038/nature12373"),
        ("doi:10.1038/nature12373", "10.1038/nature12373"),
        ("doi: 10.1038/nature12373", "10.1038/nature12373"),
        ("  10.1038/nature12373  ", "10.1038/nature12373"),
        ("not-a-doi", ""),
        ("", ""),
    ],
)
def test_normalize_doi(raw, expected):
    assert _normalize_doi(raw) == expected


# ── _crossref_to_zotero ─────────────────────────────────────────────────────

def test_crossref_to_zotero_journal_article():
    cr = {
        "type": "journal-article",
        "title": ["Test Title"],
        "DOI": "10.1234/test",
        "URL": "https://example.org",
        "abstract": "An abstract.",
        "container-title": ["Journal of Testing"],
        "volume": "42",
        "issue": "3",
        "page": "100-120",
        "publisher": "Test Publisher",
        "ISSN": ["1234-5678"],
        "created": {"date-parts": [[2023, 6, 15]]},
        "author": [
            {"given": "Alice", "family": "Smith"},
            {"name": "Bob Jones"},
        ],
    }
    result = _crossref_to_zotero(cr)
    assert result["itemType"] == ItemType.JOURNAL_ARTICLE
    assert result["title"] == "Test Title"
    assert result["DOI"] == "10.1234/test"
    assert result["date"] == "2023-06-15"
    assert result["publicationTitle"] == "Journal of Testing"
    assert result["volume"] == "42"
    assert result["issue"] == "3"
    assert result["pages"] == "100-120"
    assert result["publisher"] == "Test Publisher"
    assert result["ISSN"] == "1234-5678"
    assert result["abstractNote"] == "An abstract."
    assert len(result["creators"]) == 2
    assert result["creators"][0] == {
        "creatorType": "author", "firstName": "Alice", "lastName": "Smith",
    }
    assert result["creators"][1] == {
        "creatorType": "author", "name": "Bob Jones",
    }


def test_crossref_to_zotero_book():
    cr = {
        "type": "book",
        "title": ["A Great Book"],
        "created": {"date-parts": [[2020]]},
        "author": [],
    }
    result = _crossref_to_zotero(cr)
    assert result["itemType"] == ItemType.BOOK
    assert result["date"] == "2020"


def test_crossref_to_zotero_book_section():
    cr = {
        "type": "book-chapter",
        "title": ["Chapter One"],
        "created": {"date-parts": [[2021, 3]]},
        "author": [],
    }
    result = _crossref_to_zotero(cr)
    assert result["itemType"] == ItemType.BOOK_SECTION
    assert result["date"] == "2021-03"


def test_crossref_to_zotero_conference():
    cr = {
        "type": "proceedings-article",
        "title": ["Conf Paper"],
        "created": {"date-parts": [[None]]},
        "author": [],
        "container-title": ["Proc. of SE 2021"],
    }
    result = _crossref_to_zotero(cr)
    assert result["itemType"] == ItemType.CONFERENCE_PAPER
    assert result["date"] == ""
    assert result["proceedingsTitle"] == "Proc. of SE 2021"
    assert "publicationTitle" not in result


def test_crossref_to_zotero_missing_fields():
    cr: dict = {}
    result = _crossref_to_zotero(cr)
    assert result["itemType"] == ItemType.JOURNAL_ARTICLE
    assert result["title"] == ""
    assert result["creators"] == []
    assert result["date"] == ""


# ── _format_creators ────────────────────────────────────────────────────────

def test_format_creators_name_only():
    assert _format_creators([{"name": "Alice Smith"}]) == "Alice Smith"


def test_format_creators_first_last():
    assert _format_creators([
        {"firstName": "Alice", "lastName": "Smith"},
    ]) == "Smith, Alice"


def test_format_creators_last_only():
    assert _format_creators([{"lastName": "Smith"}]) == "Smith"


def test_format_creators_mixed():
    result = _format_creators([
        {"name": "Org Author"},
        {"firstName": "Alice", "lastName": "Smith"},
        {"lastName": "Jones"},
    ])
    assert result == "Org Author; Smith, Alice; Jones"


def test_format_creators_empty():
    assert _format_creators([]) == ""


# ── _format_item ────────────────────────────────────────────────────────────

def test_format_item_basic():
    item = {
        "key": "ABC12345",
        "version": 42,
        "data": {
            "itemType": "journalArticle",
            "title": "A Paper",
            "date": "2023",
            "dateAdded": "2023-01-01T00:00:00Z",
            "dateModified": "2023-06-01T00:00:00Z",
            "creators": [{"firstName": "Alice", "lastName": "Smith"}],
            "abstractNote": "Short abstract.",
            "publicationTitle": "Nature",
            "DOI": "10.1234/test",
            "url": "https://example.org",
            "tags": [{"tag": "ml"}, {"tag": "nlp"}],
            "collections": ["COL1"],
            "extra": "",
        },
    }
    result = _format_item(item)
    assert result["key"] == "ABC12345"
    assert result["version"] == 42
    assert result["item_type"] == "journalArticle"
    assert result["title"] == "A Paper"
    assert result["creators"] == "Smith, Alice"
    assert result["abstract"] == "Short abstract."
    assert result["truncated"] is False
    assert result["doi"] == "10.1234/test"
    assert result["tags"] == ["ml", "nlp"]
    assert result["collections"] == ["COL1"]


def test_format_item_truncated_abstract():
    long_abstract = "x" * 600
    item = {
        "key": "K1",
        "version": 1,
        "data": {
            "itemType": "journalArticle",
            "title": "T",
            "date": "",
            "dateAdded": "",
            "dateModified": "",
            "creators": [],
            "abstractNote": long_abstract,
            "publicationTitle": "",
            "DOI": "",
            "url": "",
            "tags": [],
            "collections": [],
            "extra": "",
        },
    }
    result = _format_item(item)
    assert result["truncated"] is True
    assert len(result["abstract"]) == 500


def test_format_item_no_abstract():
    item = {
        "key": "K2",
        "version": 1,
        "data": {
            "itemType": "note",
            "title": "",
            "date": "",
            "dateAdded": "",
            "dateModified": "",
            "creators": [],
            "publicationTitle": "",
            "DOI": "",
            "url": "",
            "tags": [],
            "collections": [],
            "extra": "",
        },
    }
    result = _format_item(item)
    assert result["abstract"] == ""
    assert result["truncated"] is False
