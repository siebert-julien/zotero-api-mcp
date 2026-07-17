# Contributing to zotero-api-mcp

Thanks for your interest in contributing! This document outlines the process.

## Development Setup

```bash
# Clone and enter the repo
git clone https://github.com/siebert-julien/zotero-api-mcp.git
cd zotero-api-mcp

# Create venv and install dependencies (requires uv)
uv sync --group dev
```

## Justfile Commands

This project uses [just](https://github.com/casey/just) as a cross-platform command runner:

| Command | Description |
|---|---|
| `just test` | Run tests with current Python (fast, for development) |
| `just test-all` | Run full CI matrix locally via tox (same as GitHub Actions) |
| `just version` | Show current version |
| `just bump-patch` | Bump patch version, create git tag + commit |
| `just bump-minor` | Bump minor version |
| `just bump-major` | Bump major version |
| `just build` | Build the package |
| `just clean` | Remove build artifacts |

## Running Tests

```bash
just test        # Quick: current Python only
just test-all    # Full: Python 3.12, 3.13, 3.14 via tox
```

Tests are split into:
- **Unit tests** (`tests/test_validation.py`, `tests/test_helpers.py`) — no external dependencies
- **Integration tests** (`tests/test_integration.py`) — require a running Zotero instance; skipped automatically when unavailable

## Code Style

- Follow [PEP 8](https://peps.python.org/pep-0008/)
- Use type hints for all public functions
- Keep tools focused: one MCP tool = one Zotero API endpoint
- No AI/semantic search features — this is a 1:1 API mapping

## Pull Request Process

1. Fork the repo and create a feature branch
2. Add tests for new functionality
3. Run `just test-all` to verify all Python versions pass
4. Update documentation if adding/changing tools
5. Submit a PR against `main`

## Adding a New Tool

1. Add the function in the appropriate module under `src/zotero_api_mcp/tools/`
2. Register it in `src/zotero_api_mcp/server.py`
3. Add tests in `tests/`
4. Document the tool in `README.md` under the Tools section

## Architecture

```
src/zotero_api_mcp/
├── server.py          # MCP server definition, tool registration
├── client.py          # Zotero API client (pyzotero wrapper)
├── config.py          # Settings via pydantic-settings
├── models.py          # Pydantic models for tool parameters
├── constants.py       # Enums and constants
├── cli.py             # CLI entry point (serve, setup)
└── tools/
    ├── search.py      # Search & discovery tools
    ├── items.py       # Item CRUD tools
    ├── collections.py # Collection management tools
    ├── notes.py       # Note tools
    ├── annotations.py # Annotation tools
    └── attachments.py # Attachment tools
```

## Questions?

Open a [GitHub Discussion](https://github.com/siebert-julien/zotero-api-mcp/discussions) or an [issue](https://github.com/siebert-julien/zotero-api-mcp/issues).
