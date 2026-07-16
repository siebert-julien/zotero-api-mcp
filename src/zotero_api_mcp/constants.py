"""Shared constants and response helpers for zotero-api-mcp."""

from __future__ import annotations

import re
from enum import StrEnum

# ── Custom Exceptions ──────────────────────────────────────────────────────


class ZoteroAPIError(Exception):
    """Custom exception for Zotero API errors."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


class ZoteroConnectionError(ZoteroAPIError):
    """Exception raised when connection to Zotero fails."""

    pass


class ZoteroValidationError(ZoteroAPIError):
    """Exception raised for validation errors."""

    pass


# ── Pagination Constants ────────────────────────────────────────────────────

DEFAULT_PAGE_SIZE = 100
MAX_PAGE_SIZE = 100
DEFAULT_TIMEOUT = 15
MAX_RETRY_ATTEMPTS = 3
RETRY_WAIT_MIN = 2
RETRY_WAIT_MAX = 10


# ── Validation Limits ──────────────────────────────────────────────────────

MAX_ABSTRACT_LENGTH = 500
MAX_SEARCH_LIMIT = 100
MIN_SEARCH_LIMIT = 1
DEFAULT_MAX_ITEMS = 5000  # Default limit for fetching items
MAX_FILE_SIZE_MB = 50  # Maximum file size for attachments (MB)
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024


# ── Error Message Templates ────────────────────────────────────────────────

ERROR_INVALID_KEY = "Invalid {} key: {}"
ERROR_API_FAILURE = "Zotero API request failed: {}"
ERROR_NETWORK_FAILURE = "Network error: {}"
ERROR_CONNECTION_FAILED = "Failed to connect to Zotero: {}"


# ── Item Types ─────────────────────────────────────────────────────────────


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


# Zotero keys are 8-character alphanumeric strings
_KEY_RE = re.compile(r"^[A-Z0-9]{8}$")


def is_valid_key(key: str) -> bool:
    """Check if a string looks like a valid Zotero item/collection key."""
    return bool(_KEY_RE.match(key))


def _ok(data: dict | None = None) -> dict:
    """Wrap a successful result with status='ok'."""
    result: dict = {"status": "ok"}
    if data:
        result.update(data)
    return result


def _err(message: str) -> dict:
    """Wrap an error result with status='error'."""
    return {"status": "error", "message": message}
