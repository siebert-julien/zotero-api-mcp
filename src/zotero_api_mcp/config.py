"""Configuration management for zotero-api-mcp."""

from __future__ import annotations

import getpass
import logging
import os
import sys
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

CONFIG_DIR = Path.home() / ".config" / "zotero-api-mcp"
CONFIG_PATH = CONFIG_DIR / "config.json"


def _restrict_permissions(path: Path) -> None:
    """Set restrictive permissions on a file or directory."""
    try:
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.kernel32.SetFileAttributesW(
                str(path), 0x02  # FILE_ATTRIBUTE_HIDDEN
            )
        else:
            os.chmod(path, 0o600 if path.is_file() else 0o700)
    except OSError:
        pass


class Settings(BaseSettings):
    """Zotero API MCP configuration loaded from env vars and .env file."""

    model_config = SettingsConfigDict(env_prefix="ZOTERO_", env_file=".env")

    library_id: str = ""
    api_key: SecretStr = SecretStr("")
    library_type: str = "user"  # "user" or "group"
    local_mode: bool = Field(default=False, validation_alias="ZOTERO_LOCAL")
    local_endpoint: str = "http://localhost:23119"
    default_timeout: int = 15

    @property
    def is_configured(self) -> bool:
        """Check if enough config is present to connect."""
        if self.local_mode:
            return True
        return bool(self.api_key.get_secret_value() and self.library_id)

    def to_dict(self) -> dict:
        return {
            "api_key": self.api_key.get_secret_value(),
            "library_id": self.library_id,
            "library_type": self.library_type,
            "local_mode": self.local_mode,
            "local_endpoint": self.local_endpoint,
        }


def save_config(settings: Settings) -> None:
    """Save configuration to file with restrictive permissions."""
    import json

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    _restrict_permissions(CONFIG_DIR)

    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(settings.to_dict(), f, indent=2)

    _restrict_permissions(CONFIG_PATH)


def setup_wizard() -> None:
    """Interactive setup wizard for configuring zotero-api-mcp."""
    print("=== zotero-api-mcp Setup ===\n")

    print("How do you want to connect to Zotero?\n")
    print("  1. Web API (api.zotero.org) — works from any machine")
    print("  2. Local API (localhost:23119) — requires Zotero running locally\n")

    choice = input("Choose [1/2] (default: 1): ").strip() or "1"

    if choice == "2":
        settings = Settings(local_mode=True)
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

        lib_type = input("Library type [user/group] (default: user): ").strip() or "user"
        if lib_type not in ("user", "group"):
            print("Error: Library type must be 'user' or 'group'.")
            sys.exit(1)

        settings = Settings(
            api_key=SecretStr(api_key),
            library_id=library_id,
            library_type=lib_type,
        )

    save_config(settings)
    print(f"\nConfiguration saved to {CONFIG_PATH}")
    api_display = settings.api_key.get_secret_value()
    if api_display and len(api_display) > 8:
        api_display = api_display[:4] + "..." + api_display[-4:]
    else:
        api_display = "(not set)"
    print(f"API Key: {api_display}")
    print(f"Library: {settings.library_id or '(local mode)'}")
    print(f"Mode: {'local' if settings.local_mode else 'web'}")
