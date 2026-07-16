"""Shared constants and response helpers for zotero-api-mcp."""

from __future__ import annotations

from enum import StrEnum


class ItemType(StrEnum):
    """Zotero item types used across tools."""
    JOURNAL_ARTICLE = "journalArticle"
    BOOK = "book"
    BOOK_SECTION = "bookSection"
    CONFERENCE_PAPER = "conferencePaper"
    PREPRINT = "preprint"
    THESIS = "thesis"
    REPORT = "report"
    WEBPAGE = "webpage"
    NOTE = "note"
    ATTACHMENT = "attachment"
    ANNOTATION = "annotation"


def _ok(data: dict | None = None) -> dict:
    """Wrap a successful result with status='ok'."""
    result: dict = {"status": "ok"}
    if data:
        result.update(data)
    return result


def _err(message: str) -> dict:
    """Wrap an error result with status='error'."""
    return {"status": "error", "message": message}
