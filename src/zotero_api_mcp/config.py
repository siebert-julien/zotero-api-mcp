"""Configuration management for zotero-api-mcp."""

from __future__ import annotations

import getpass
import json
import logging
import os
import sys
from dataclasses import dataclass
from pathlib import Path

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


def _obfuscate(value: str) -> str:
    """Obfuscate a sensitive value for display."""
    if not value or len(value) <= 8:
        return "***"
    return value[:4] + "..." + value[-4:]


@dataclass
class Config:
    """Zotero API MCP configuration."""
    api_key: str = ""
    library_id: str = ""
    library_type: str = "user"  # "user" or "group"
    local_mode: bool = False
    local_endpoint: str = "http://localhost:23119"

    @property
    def is_configured(self) -> bool:
        """Check if enough config is present to connect."""
        if self.local_mode:
            return True
        return bool(self.api_key and self.library_id)

    def to_dict(self) -> dict:
        return {
            "api_key": self.api_key,
            "library_id": self.library_id,
            "library_type": self.library_type,
            "local_mode": self.local_mode,
            "local_endpoint": self.local_endpoint,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Config":
        return cls(
            api_key=data.get("api_key", ""),
            library_id=data.get("library_id", ""),
            library_type=data.get("library_type", "user"),
            local_mode=data.get("local_mode", False),
            local_endpoint=data.get("local_endpoint", "http://localhost:23119"),
        )


def get_config() -> Config:
    """Load configuration from file, with env var overrides."""
    config = Config()

    # Load from file
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                data = json.load(f)
            config = Config.from_dict(data)
        except (json.JSONDecodeError, OSError):
            logger.warning("Failed to load config from %s, using defaults", CONFIG_PATH, exc_info=True)

    # Env var overrides
    if env_key := os.getenv("ZOTERO_API_KEY"):
        config.api_key = env_key
    if env_lib := os.getenv("ZOTERO_LIBRARY_ID"):
        config.library_id = env_lib
    if env_type := os.getenv("ZOTERO_LIBRARY_TYPE"):
        config.library_type = env_type
    if os.getenv("ZOTERO_LOCAL", "").lower() in ("true", "yes", "1"):
        config.local_mode = True

    return config


def save_config(config: Config) -> None:
    """Save configuration to file with restrictive permissions."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    _restrict_permissions(CONFIG_DIR)

    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config.to_dict(), f, indent=2)

    _restrict_permissions(CONFIG_PATH)


def setup_wizard() -> None:
    """Interactive setup wizard for configuring zotero-api-mcp."""
    print("=== zotero-api-mcp Setup ===\n")

    print("How do you want to connect to Zotero?\n")
    print("  1. Web API (api.zotero.org) — works from any machine")
    print("  2. Local API (localhost:23119) — requires Zotero running locally\n")

    choice = input("Choose [1/2] (default: 1): ").strip() or "1"

    if choice == "2":
        config = Config(local_mode=True)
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

        config = Config(
            api_key=api_key,
            library_id=library_id,
            library_type=lib_type,
        )

    save_config(config)
    print(f"\nConfiguration saved to {CONFIG_PATH}")
    print(f"API Key: {_obfuscate(config.api_key) if config.api_key else '(not set)'}")
    print(f"Library: {config.library_id or '(local mode)'}")
    print(f"Mode: {'local' if config.local_mode else 'web'}")
