"""Unit tests for get_zotero_client() override behavior."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from zotero_api_mcp.client import get_zotero_client


class TestGetZoteroClientOverrides:
    """Test that library_id/library_type overrides work correctly."""

    @patch("zotero_api_mcp.client.Settings")
    @patch("zotero_api_mcp.client.zotero.Zotero")
    def test_no_overrides_uses_defaults(self, mock_zotero, mock_settings):
        """When no overrides are given, use settings defaults."""
        mock_settings.return_value.local_mode = False
        mock_settings.return_value.library_id = "123456"
        mock_settings.return_value.library_type = "user"
        mock_settings.return_value.api_key.get_secret_value.return_value = "fake-key"

        get_zotero_client()

        mock_zotero.assert_called_once_with(
            library_id="123456",
            library_type="user",
            api_key="fake-key",
        )

    @patch("zotero_api_mcp.client.Settings")
    @patch("zotero_api_mcp.client.zotero.Zotero")
    def test_library_id_override(self, mock_zotero, mock_settings):
        """library_id override replaces the default."""
        mock_settings.return_value.local_mode = False
        mock_settings.return_value.library_id = "123456"
        mock_settings.return_value.library_type = "user"
        mock_settings.return_value.api_key.get_secret_value.return_value = "fake-key"

        get_zotero_client(library_id="999999")

        mock_zotero.assert_called_once_with(
            library_id="999999",
            library_type="user",
            api_key="fake-key",
        )

    @patch("zotero_api_mcp.client.Settings")
    @patch("zotero_api_mcp.client.zotero.Zotero")
    def test_library_type_override(self, mock_zotero, mock_settings):
        """library_type override replaces the default."""
        mock_settings.return_value.local_mode = False
        mock_settings.return_value.library_id = "123456"
        mock_settings.return_value.library_type = "user"
        mock_settings.return_value.api_key.get_secret_value.return_value = "fake-key"

        get_zotero_client(library_type="group")

        mock_zotero.assert_called_once_with(
            library_id="123456",
            library_type="group",
            api_key="fake-key",
        )

    @patch("zotero_api_mcp.client.Settings")
    @patch("zotero_api_mcp.client.zotero.Zotero")
    def test_both_overrides(self, mock_zotero, mock_settings):
        """Both overrides replace both defaults."""
        mock_settings.return_value.local_mode = False
        mock_settings.return_value.library_id = "123456"
        mock_settings.return_value.library_type = "user"
        mock_settings.return_value.api_key.get_secret_value.return_value = "fake-key"

        get_zotero_client(library_id="6612507", library_type="group")

        mock_zotero.assert_called_once_with(
            library_id="6612507",
            library_type="group",
            api_key="fake-key",
        )

    @patch("zotero_api_mcp.client.Settings")
    @patch("zotero_api_mcp.client.zotero.Zotero")
    def test_empty_string_treated_as_none(self, mock_zotero, mock_settings):
        """Empty string overrides should fall back to defaults (same as None)."""
        mock_settings.return_value.local_mode = False
        mock_settings.return_value.library_id = "123456"
        mock_settings.return_value.library_type = "user"
        mock_settings.return_value.api_key.get_secret_value.return_value = "fake-key"

        get_zotero_client(library_id="", library_type="")

        mock_zotero.assert_called_once_with(
            library_id="123456",
            library_type="user",
            api_key="fake-key",
        )

    @patch("zotero_api_mcp.client.Settings")
    @patch("zotero_api_mcp.client.get_local_client")
    def test_local_mode_ignores_overrides(self, mock_local, mock_settings):
        """In local mode, overrides are ignored and local client is used."""
        mock_settings.return_value.local_mode = True
        mock_local.return_value = MagicMock()

        get_zotero_client(library_id="999999", library_type="group")

        mock_local.assert_called_once()
