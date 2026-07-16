"""Configuration management for zotero-api-mcp.

All configuration is read from environment variables (ZOTERO_* prefix) and/or
a .env file. No config files are written to disk — MCP clients configure the
server via environment variables in mcp.json or the .env file.
"""

from __future__ import annotations

import getpass
import logging
import sys

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Zotero API MCP configuration loaded from env vars and .env file.

    Environment variables (all prefixed with ZOTERO_):
        ZOTERO_API_KEY       — Web API key (from zotero.org/settings/keys)
        ZOTERO_LIBRARY_ID    — User or group library ID
        ZOTERO_LIBRARY_TYPE  — "user" or "group" (default: user)
        ZOTERO_LOCAL         — Set to "true"/"1" for local read-only mode
        ZOTERO_LOCAL_ENDPOINT— Local API URL (default: http://localhost:23119)
    """

    model_config = SettingsConfigDict(env_prefix="ZOTERO_", env_file=".env")

    library_id: str = ""
    api_key: SecretStr = SecretStr("")
    library_type: str = "user"  # "user" or "group"
    local_mode: bool = Field(default=False, validation_alias="ZOTERO_LOCAL")
    local_endpoint: str = "http://localhost:23119"
    default_timeout: int = 15

    @field_validator("library_type")
    @classmethod
    def validate_library_type(cls, v: str) -> str:
        """Validate library_type is either 'user' or 'group'."""
        if v not in ("user", "group"):
            logger.warning("Invalid library_type '%s', defaulting to 'user'", v)
            return "user"
        return v

    @field_validator("local_endpoint")
    @classmethod
    def validate_local_endpoint(cls, v: str) -> str:
        """Validate local_endpoint is a valid URL."""
        if not v.startswith(("http://", "https://")):
            logger.warning(
                "Invalid local_endpoint '%s', must start with http:// or https://", v
            )
            return "http://localhost:23119"
        return v

    @property
    def is_configured(self) -> bool:
        """Check if enough config is present to connect."""
        if self.local_mode:
            return True
        return bool(self.api_key.get_secret_value() and self.library_id)


def setup_wizard() -> None:
    """Interactive setup wizard that writes a .env file.

    The .env file is read automatically by pydantic-settings on next startup.
    MCP clients can also set these variables directly in mcp.json.
    """
    from pathlib import Path

    env_path = Path(".env")
    print("=== zotero-api-mcp Setup ===\n")

    print("How do you want to connect to Zotero?\n")
    print("  1. Web API (api.zotero.org) — works from any machine")
    print("  2. Local API (localhost:23119) — requires Zotero running locally\n")

    choice = input("Choose [1/2] (default: 1): ").strip() or "1"

    lines: list[str] = []

    if choice == "2":
        lines.append("# zotero-api-mcp configuration (local mode)")
        lines.append("ZOTERO_LOCAL=true")
        print("\nLocal mode selected. Make sure Zotero is running with")
        print("'Allow other applications to access Zotero' enabled in Preferences.")
    else:
        print("\nYou need a Zotero API key. Create one at:")
        print("  https://www.zotero.org/settings/keys\n")
        api_key = getpass.getpass("Zotero API Key: ").strip()
        if not api_key:
            print("Error: API key is required for web API mode.")
            sys.exit(1)

        library_id = input("Zotero Library ID (User or Group ID): ").strip()
        if not library_id:
            print("Error: Library ID is required.")
            sys.exit(1)

        lib_type = (
            input("Library type [user/group] (default: user): ").strip() or "user"
        )
        if lib_type not in ("user", "group"):
            print("Error: Library type must be 'user' or 'group'.")
            sys.exit(1)

        lines.append("# zotero-api-mcp configuration")
        lines.append(f"ZOTERO_API_KEY={api_key}")
        lines.append(f"ZOTERO_LIBRARY_ID={library_id}")
        lines.append(f"ZOTERO_LIBRARY_TYPE={lib_type}")

        # Show redacted key for confirmation
        display = api_key
        if len(display) > 8:
            display = display[:4] + "..." + display[-4:]
        print(f"\nAPI Key: {display}")
        print(f"Library: {library_id}")
        print("Mode: web")

    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nConfiguration written to {env_path.resolve()}")
    print("Add this file to your .gitignore to avoid committing secrets.")
