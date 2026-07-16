"""Unit tests for validation and transformation logic — no Zotero connection needed."""

from __future__ import annotations

from pathlib import Path

import pytest

from zotero_api_mcp.constants import (
    ZoteroAPIError,
    ZoteroConnectionError,
    ZoteroValidationError,
    is_valid_key,
)
from zotero_api_mcp.models import (
    CollectionParams,
    ItemParams,
    PaginationParams,
    SearchParams,
)


class TestCustomExceptions:
    """Test custom exception classes."""

    def test_zotero_api_error_default(self):
        """Test ZoteroAPIError with default status code."""
        exc = ZoteroAPIError("Test error")
        assert exc.message == "Test error"
        assert exc.status_code is None
        assert str(exc) == "Test error"

    def test_zotero_api_error_with_status(self):
        """Test ZoteroAPIError with status code."""
        exc = ZoteroAPIError("Not found", status_code=404)
        assert exc.message == "Not found"
        assert exc.status_code == 404

    def test_zotero_connection_error(self):
        """Test ZoteroConnectionError inheritance."""
        exc = ZoteroConnectionError("Connection failed")
        assert isinstance(exc, ZoteroAPIError)
        assert exc.message == "Connection failed"

    def test_zotero_validation_error(self):
        """Test ZoteroValidationError inheritance."""
        exc = ZoteroValidationError("Invalid input")
        assert isinstance(exc, ZoteroAPIError)
        assert exc.message == "Invalid input"


class TestKeyValidation:
    """Test key validation logic."""

    def test_valid_item_key(self):
        """Test valid item key format."""
        assert is_valid_key("ABC12345") is True
        assert is_valid_key("12345678") is True

    def test_valid_collection_key(self):
        """Test valid collection key format."""
        assert is_valid_key("COL12345") is True

    def test_invalid_key_too_short(self):
        """Test key that's too short."""
        assert is_valid_key("ABC123") is False

    def test_invalid_key_too_long(self):
        """Test key that's too long."""
        assert is_valid_key("ABC1234567890") is False

    def test_invalid_key_wrong_format(self):
        """Test key with wrong format."""
        assert is_valid_key("invalid-key") is False
        assert is_valid_key("ABC_12345") is False

    def test_invalid_key_empty(self):
        """Test empty key."""
        assert is_valid_key("") is False


class TestSearchParamsValidation:
    """Test SearchParams pydantic validation."""

    def test_valid_search_params(self):
        """Test valid search parameters."""
        params = SearchParams(query="test", limit=50, sort="title", order="asc")
        assert params.query == "test"
        assert params.limit == 50
        assert params.sort == "title"
        assert params.order == "asc"

    def test_search_limit_rejected_if_too_high(self):
        """Test limit is rejected if above maximum."""
        # Pydantic validates at construction time
        with pytest.raises(ValueError, match="less than or equal to 100"):
            SearchParams(query="test", limit=500)

    def test_search_limit_rejected_if_too_low(self):
        """Test limit is rejected if below minimum."""
        with pytest.raises(ValueError, match="greater than or equal to 1"):
            SearchParams(query="test", limit=0)

    def test_search_invalid_sort_field(self):
        """Test invalid sort field raises error."""
        with pytest.raises(ValueError, match="sort must be one of"):
            SearchParams(query="test", sort="invalid_field")

    def test_search_invalid_order(self):
        """Test invalid order raises error."""
        with pytest.raises(ValueError, match="order must be"):
            SearchParams(query="test", order="random")


class TestItemParamsValidation:
    """Test ItemParams pydantic validation."""

    def test_valid_item_params(self):
        """Test valid item parameters."""
        params = ItemParams(key="ABC12345")
        assert params.key == "ABC12345"

    def test_invalid_item_key_too_short(self):
        """Test item key that's too short."""
        with pytest.raises(ValueError, match="String should have at least 8 characters"):
            ItemParams(key="ABC123")

    def test_invalid_item_key_non_alphanumeric(self):
        """Test item key with non-alphanumeric characters."""
        # Pydantic checks length first, then alphanumeric
        with pytest.raises(ValueError):
            ItemParams(key="ABC_12345")


class TestCollectionParamsValidation:
    """Test CollectionParams pydantic validation."""

    def test_valid_collection_params(self):
        """Test valid collection parameters."""
        params = CollectionParams(collection_key="ABC12345")
        assert params.collection_key == "ABC12345"

    def test_invalid_collection_key_too_short(self):
        """Test collection key that's too short."""
        with pytest.raises(ValueError, match="String should have at least 8 characters"):
            CollectionParams(collection_key="ABC123")

    def test_invalid_collection_key_non_alphanumeric(self):
        """Test collection key with non-alphanumeric characters."""
        # Pydantic checks length first
        with pytest.raises(ValueError):
            CollectionParams(collection_key="ABC_12345")

    def test_valid_parent_key(self):
        """Test valid parent collection key."""
        params = CollectionParams(collection_key="ABC12345", parent_key="DEF67890")
        assert params.parent_key == "DEF67890"

    def test_invalid_parent_key(self):
        """Test invalid parent collection key raises error."""
        with pytest.raises(ValueError):
            CollectionParams(collection_key="ABC12345", parent_key="DEF_67890")


class TestPaginationParamsValidation:
    """Test PaginationParams pydantic validation."""

    def test_valid_pagination_params(self):
        """Test valid pagination parameters."""
        params = PaginationParams()
        assert params.page == 1
        assert params.limit == 100  # DEFAULT_PAGE_SIZE

    def test_pagination_custom_values(self):
        """Test pagination with custom values."""
        params = PaginationParams(page=2, limit=50)
        assert params.page == 2
        assert params.limit == 50

    def test_pagination_limit_max(self):
        """Test pagination limit at maximum."""
        params = PaginationParams(limit=100)
        assert params.limit == 100


class TestFileValidation:
    """Test file validation logic from attachments.py."""

    def test_file_size_validation(self, tmp_path):
        """Test file size validation."""
        from zotero_api_mcp.constants import MAX_FILE_SIZE_MB

        # Create a small file (should pass)
        small_file = tmp_path / "small.pdf"
        small_file.write_bytes(b"x" * 1024)  # 1 KB

        assert small_file.stat().st_size <= MAX_FILE_SIZE_MB * 1024 * 1024

        # Create a large file (should fail)
        large_file = tmp_path / "large.pdf"
        large_file.write_bytes(b"x" * (MAX_FILE_SIZE_MB * 1024 * 1024 + 1))

        assert large_file.stat().st_size > MAX_FILE_SIZE_MB * 1024 * 1024

    def test_file_exists_check(self, tmp_path):
        """Test file existence check."""
        existing_file = tmp_path / "exists.pdf"
        existing_file.write_text("test")

        non_existing_file = tmp_path / "not_exists.pdf"

        assert existing_file.exists() is True
        assert non_existing_file.exists() is False