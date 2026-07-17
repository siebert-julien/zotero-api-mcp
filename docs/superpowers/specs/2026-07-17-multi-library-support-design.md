# Multi-Library Support via Per-Call Override

**Date**: 2026-07-17
**Status**: Approved

## Problem

The MCP server connects to a single Zotero library configured via environment variables (`ZOTERO_LIBRARY_ID`, `ZOTERO_LIBRARY_TYPE`). Users with access to multiple group libraries must reconfigure and restart the server to switch between them. This is impractical for AI agent workflows that need to query different libraries in the same session.

## Design

Add optional `library_id` and `library_type` parameters to every MCP tool. When provided, they override the configured defaults for that single call. When omitted, behavior is identical to today — zero breaking changes.

### Rationale for per-call overrides (vs session-level switch)

- **Stateless**: MCP tools are inherently stateless; no hidden mutable state
- **Explicit**: Every call self-documents which library it targets
- **No race conditions**: Safe for concurrent MCP clients
- **LLM-friendly**: Models handle explicit parameters better than implicit state
- **Composable**: Query multiple libraries in parallel within a single turn

## Changes

### 1. `client.py` — `get_zotero_client()` accepts optional overrides

```python
def get_zotero_client(
    library_id: str | None = None,
    library_type: str | None = None,
) -> zotero.Zotero:
```

When `library_id` or `library_type` is provided (non-empty), it overrides the config default. Empty string or `None` means "use default."

### 2. All 22 tools get two new optional keyword-only parameters

```python
def zotero_*(..., *, library_id: str = "", library_type: str = "") -> dict:
```

Parameters are keyword-only (after `*`) to avoid ambiguity with existing positional params.

### 3. Tool docstrings updated

Each tool's docstring gets a new section documenting the `library_id` and `library_type` parameters.

## Affected tools

| Module | Tools |
|---|---|
| `search.py` | `zotero_search_items`, `zotero_get_item`, `zotero_get_item_children`, `zotero_search_collections`, `zotero_get_collection_items`, `zotero_search_tags`, `zotero_get_trash`, `zotero_get_library_stats`, `zotero_get_groups` |
| `items.py` | `zotero_add_by_doi`, `zotero_add_by_arxiv`, `zotero_add_by_isbn`, `zotero_update_item`, `zotero_delete_items` |
| `collections.py` | `zotero_create_collection`, `zotero_add_to_collection`, `zotero_remove_from_collection` |
| `notes.py` | `zotero_add_note`, `zotero_read_note` |
| `annotations.py` | `zotero_read_annotations` |
| `attachments.py` | `zotero_add_attachment`, `zotero_read_attachment` |

## What does NOT change

- `config.py` — no new fields
- `models.py` — no changes
- `constants.py` — no changes
- `cli.py` — no changes
- Existing tests pass unchanged

## Edge cases

- **Local mode**: overrides are ignored (local API only supports user library 0)
- **Invalid library_type**: pyzotero raises an error, surfaced as `_err(...)`
- **No access to group**: Zotero API returns 403, surfaced naturally
- **Empty string**: means "use default" — consistent with FastMCP optional string handling

## Usage

Configure once with personal library defaults:

```json
{
  "env": {
    "ZOTERO_API_KEY": "xxx",
    "ZOTERO_LIBRARY_ID": "123456",
    "ZOTERO_LIBRARY_TYPE": "user"
  }
}
```

Query any group on the fly:

```
zotero_search_items(query="transformers", library_id="<group-id>", library_type="group")
zotero_get_collection_items("ABC12345", library_id="<group-id>", library_type="group")
zotero_search_items(query="ML")  # defaults to personal library
```
