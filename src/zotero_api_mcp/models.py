"""Pydantic models for parameter validation."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from zotero_api_mcp.constants import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    MAX_SEARCH_LIMIT,
    MIN_SEARCH_LIMIT,
)


class SearchParams(BaseModel):
    """Parameters for search operations."""

    query: str = Field(..., min_length=1, max_length=500)
    limit: int = Field(default=20, ge=MIN_SEARCH_LIMIT, le=MAX_SEARCH_LIMIT)
    sort: str = Field(default="relevance")
    order: str = Field(default="desc")
    item_type: str | None = None

    @field_validator("sort")
    @classmethod
    def validate_sort(cls, v: str) -> str:
        """Validate sort field."""
        allowed = {"relevance", "date", "title", "creator", "itemType", "dateAdded", "dateModified"}
        if v not in allowed:
            raise ValueError(f"sort must be one of: {', '.join(sorted(allowed))}")
        return v

    @field_validator("order")
    @classmethod
    def validate_order(cls, v: str) -> str:
        """Validate order field."""
        if v not in {"asc", "desc"}:
            raise ValueError("order must be 'asc' or 'desc'")
        return v


class ItemParams(BaseModel):
    """Parameters for item operations."""

    key: str = Field(..., min_length=8, max_length=8)
    version: int | None = Field(default=None, ge=0)

    @field_validator("key")
    @classmethod
    def validate_key(cls, v: str) -> str:
        """Validate item key format."""
        if not v.isalnum():
            raise ValueError("key must be alphanumeric")
        return v


class CollectionParams(BaseModel):
    """Parameters for collection operations."""

    collection_key: str = Field(..., min_length=8, max_length=8)
    parent_key: str | None = Field(default=None, min_length=8, max_length=8)

    @field_validator("collection_key", "parent_key")
    @classmethod
    def validate_keys(cls, v: str | None) -> str | None:
        """Validate collection key format."""
        if v is None:
            return None
        if not v.isalnum():
            raise ValueError("key must be alphanumeric")
        return v


class PaginationParams(BaseModel):
    """Parameters for pagination."""

    page: int = Field(default=1, ge=1)
    limit: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)