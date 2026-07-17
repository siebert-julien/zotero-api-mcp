"""zotero-api-mcp: A clean, one-to-one MCP server for the Zotero API."""

from importlib.metadata import version

import logging
import sys

__version__ = version("zotero-api-mcp")


class _VersionFilter(logging.Filter):
    """Inject the package version into every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.version = __version__
        return True


# Configure root logger for the package
handler = logging.StreamHandler(sys.stderr)
handler.setFormatter(
    logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - [v%(version)s] %(message)s"
    )
)
handler.addFilter(_VersionFilter())

root_logger = logging.getLogger()
root_logger.handlers.clear()
root_logger.addHandler(handler)
root_logger.setLevel(logging.INFO)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
