"""CLI entry point for zotero-api-mcp."""

from __future__ import annotations

import argparse
import logging
import sys

from zotero_api_mcp.config import Settings, setup_wizard
from zotero_api_mcp.client import check_connection

logger = logging.getLogger(__name__)


def cmd_serve(args) -> None:
    """Start the MCP server."""
    from zotero_api_mcp.server import create_server

    settings = Settings()
    if not settings.is_configured:
        logger.error("zotero-api-mcp is not configured. Run 'zotero-api-mcp setup' first.")
        sys.exit(1)

    server = create_server()
    transport = getattr(args, "transport", "stdio")
    server.run(transport=transport)


def cmd_setup(args) -> None:
    """Run the interactive setup wizard."""
    setup_wizard()


def cmd_status(args) -> None:
    """Show connection status and configuration."""
    settings = Settings()

    print("=== zotero-api-mcp Status ===")
    print("Mode: %s", "local" if settings.local_mode else "web")
    print("Library ID: %s", settings.library_id or "(local)")
    print("Library Type: %s", settings.library_type)
    api_key = settings.api_key.get_secret_value()
    print("API Key: %s", "configured" if api_key else "not set")

    if settings.is_configured:
        print("Checking connection...")
        status = check_connection()
        if status["connected"]:
            print("Connection: OK")
        else:
            print("Connection: FAILED — %s", status.get("error", "unknown error"))
    else:
        print("Not configured. Run 'zotero-api-mcp setup' to configure.")


def main() -> None:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="zotero-api-mcp",
        description="A clean, one-to-one MCP server for the Zotero API",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__import__('zotero_api_mcp').__version__}",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # serve
    serve_parser = subparsers.add_parser("serve", help="Start the MCP server")
    serve_parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "http"],
        default="stdio",
        help="Transport protocol (default: stdio)",
    )
    serve_parser.set_defaults(func=cmd_serve)

    # setup
    setup_parser = subparsers.add_parser("setup", help="Configure zotero-api-mcp")
    setup_parser.set_defaults(func=cmd_setup)

    # status
    status_parser = subparsers.add_parser(
        "status", help="Show configuration and connection status"
    )
    status_parser.set_defaults(func=cmd_status)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()
