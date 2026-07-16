"""zotero-api-mcp: A clean, one-to-one MCP server for the Zotero API."""

import logging
import sys

# Configure root logger for the package
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stderr,
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
