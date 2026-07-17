# Agent Instructions for zotero-api-mcp

## Environment

Always use the project's virtual environment. The venv is at `.venv/` in the repo root. All Python commands (`python`, `pytest`, `tox`) must run inside it.

Activate the venv before any command:

| OS | Activation |
|----|------------|
| Windows (PowerShell) | `.\.venv\Scripts\Activate.ps1` |
| Windows (cmd) | `.\.venv\Scripts\activate.bat` |
| macOS / Linux | `source .venv/bin/activate` |

## Project Identity

**zotero-api-mcp** is a 1:1 MCP server wrapping the Zotero Web API. It exposes Zotero operations as MCP tools — no AI/semantic features, no abstraction beyond the API.

- Python ≥3.12, built with `hatchling`
- Dependencies: `fastmcp`, `pyzotero`, `requests`, `pydantic-settings`, `defusedxml`, `tenacity`
- Dev deps: `pytest`, `tox`, `bump-my-version`

## Key Rules

1. **One tool = one Zotero API endpoint.** Don't compose or add semantic layers.
2. **All public functions must have type hints.**
3. **Follow PEP 8.**
4. **Use `defusedxml` for any XML parsing** (never `xml.etree.ElementTree` directly).
5. **API keys use `SecretStr`** — never log or expose them.
6. **Tool docstrings must follow the structured format** (PURPOSE, WHEN TO USE, INPUT, OUTPUT, BEHAVIOR, EXAMPLE).

## Architecture

```
src/zotero_api_mcp/
├── server.py          # MCP server definition, tool registration
├── client.py          # Zotero API client (pyzotero wrapper)
├── config.py          # Settings via pydantic-settings
├── models.py          # Pydantic models for tool parameters
├── constants.py       # Enums, constants, response helpers (_ok/_err)
├── cli.py             # CLI entry point (serve, setup)
└── tools/
    ├── search.py      # Search & discovery
    ├── items.py       # Item CRUD (DOI, arXiv, ISBN, update, delete)
    ├── collections.py # Collection management
    ├── notes.py       # Note CRUD
    ├── annotations.py # PDF annotation reading
    └── attachments.py # File & URL attachments
```

## Common Commands

```bash
just test          # Run tests (current Python, fast)
just test-all      # Full CI matrix via tox (3.12, 3.13, 3.14)
just build         # Build the package
just bump-patch    # Bump version + git tag
```

## Adding a Tool

1. Add the function in the appropriate module under `src/zotero_api_mcp/tools/`
2. Register it in `src/zotero_api_mcp/server.py`
3. Add tests in `tests/`
4. Document in `README.md`

See [CONTRIBUTING.md](CONTRIBUTING.md) for full details.
