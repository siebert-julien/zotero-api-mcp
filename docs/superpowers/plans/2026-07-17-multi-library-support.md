# Implementation Plan: Multi-Library Support via Per-Call Override

**Date**: 2026-07-17
**Spec**: `docs/superpowers/specs/2026-07-17-multi-library-support-design.md`

## File Structure

| File | Change |
|---|---|
| `src/zotero_api_mcp/client.py` | Modify `get_zotero_client()` to accept optional overrides |
| `src/zotero_api_mcp/tools/search.py` | Add `library_id`/`library_type` params to 9 tools |
| `src/zotero_api_mcp/tools/items.py` | Add `library_id`/`library_type` params to 5 tools |
| `src/zotero_api_mcp/tools/collections.py` | Add `library_id`/`library_type` params to 3 tools |
| `src/zotero_api_mcp/tools/notes.py` | Add `library_id`/`library_type` params to 2 tools |
| `src/zotero_api_mcp/tools/annotations.py` | Add `library_id`/`library_type` params to 1 tool |
| `src/zotero_api_mcp/tools/attachments.py` | Add `library_id`/`library_type` params to 2 tools |
| `tests/test_client.py` | **New** — unit tests for `get_zotero_client()` override behavior |
| `tests/test_integration.py` | Add integration test for cross-library query |
| `README.md` | Document multi-library usage |

## Tasks

### Task 1: Modify `get_zotero_client()` in `client.py`

**Deliverable**: `get_zotero_client()` accepts optional `library_id` and `library_type` parameters.

Steps:
1. Add `library_id: str | None = None` and `library_type: str | None = None` parameters to `get_zotero_client()`
2. When both are `None` or empty, use `settings.library_id` / `settings.library_type` (current behavior)
3. When provided, use the override values
4. In local mode, log a warning and ignore overrides (local API only supports user 0)
5. Update the docstring

### Task 2: Add params to `search.py` tools (9 tools)

**Deliverable**: All 9 search tools accept optional `library_id`/`library_type`.

Steps:
1. Add `*, library_id: str = "", library_type: str = ""` to each tool signature
2. Pass `library_id` and `library_type` to `get_zotero_client()` calls
3. Update each tool's docstring INPUT section with the new params

Tools: `zotero_search_items`, `zotero_get_item`, `zotero_get_item_children`, `zotero_search_collections`, `zotero_get_collection_items`, `zotero_search_tags`, `zotero_get_trash`, `zotero_get_library_stats`, `zotero_get_groups`

### Task 3: Add params to `items.py` tools (5 tools)

**Deliverable**: All 5 item tools accept optional `library_id`/`library_type`.

Steps:
1. Add `*, library_id: str = "", library_type: str = ""` to each tool signature
2. Pass `library_id` and `library_type` to `get_zotero_client()` calls
3. Update each tool's docstring INPUT section

Tools: `zotero_add_by_doi`, `zotero_add_by_arxiv`, `zotero_add_by_isbn`, `zotero_update_item`, `zotero_delete_items`

### Task 4: Add params to `collections.py` tools (3 tools)

**Deliverable**: All 3 collection tools accept optional `library_id`/`library_type`.

Steps:
1. Add `*, library_id: str = "", library_type: str = ""` to each tool signature
2. Pass `library_id` and `library_type` to `get_zotero_client()` calls
3. Update each tool's docstring INPUT section

Tools: `zotero_create_collection`, `zotero_add_to_collection`, `zotero_remove_from_collection`

### Task 5: Add params to `notes.py` tools (2 tools)

**Deliverable**: Both note tools accept optional `library_id`/`library_type`.

Steps:
1. Add `*, library_id: str = "", library_type: str = ""` to each tool signature
2. Pass `library_id` and `library_type` to `get_zotero_client()` calls
3. Update each tool's docstring INPUT section

Tools: `zotero_add_note`, `zotero_read_note`

### Task 6: Add params to `annotations.py` tool (1 tool)

**Deliverable**: The annotation tool accepts optional `library_id`/`library_type`.

Steps:
1. Add `*, library_id: str = "", library_type: str = ""` to `zotero_read_annotations`
2. Pass `library_id` and `library_type` to `get_zotero_client()` call
3. Update docstring INPUT section

### Task 7: Add params to `attachments.py` tools (2 tools)

**Deliverable**: Both attachment tools accept optional `library_id`/`library_type`.

Steps:
1. Add `*, library_id: str = "", library_type: str = ""` to each tool signature
2. Pass `library_id` and `library_type` to `get_zotero_client()` calls
3. Update each tool's docstring INPUT section

Tools: `zotero_add_attachment`, `zotero_read_attachment`

### Task 8: Write unit tests for `get_zotero_client()` overrides

**Deliverable**: `tests/test_client.py` with tests for override behavior.

Steps:
1. Create `tests/test_client.py`
2. Test: no overrides → uses settings defaults
3. Test: `library_id` override → creates client with that ID
4. Test: `library_type` override → creates client with that type
5. Test: both overrides → creates client with both
6. Test: local mode ignores overrides
7. Test: empty string treated same as None (uses default)

### Task 9: Add integration test for cross-library query

**Deliverable**: Integration test verifying override works end-to-end.

Steps:
1. Add a test in `tests/test_integration.py` that:
   - Searches the default library (should work as before)
   - Searches with explicit `library_id`/`library_type` matching the defaults (should return same results)
   - Verifies the override parameters are passed through correctly

### Task 10: Update README

**Deliverable**: README documents multi-library usage.

Steps:
1. Add a "Multi-Library Support" section after "Web API Mode"
2. Show example of configuring defaults + overriding per call
3. Document the `library_id` and `library_type` parameters

### Task 11: Run full test suite

**Deliverable**: All tests pass.

Steps:
1. Run `just test` (unit + validation tests)
2. Run `just test-all` (full tox matrix: 3.12, 3.13, 3.14)
3. Verify no regressions

## Execution Order

```
Task 1 (client.py) ──┬── Task 2 (search.py)
                     ├── Task 3 (items.py)
                     ├── Task 4 (collections.py)
                     ├── Task 5 (notes.py)
                     ├── Task 6 (annotations.py)
                     └── Task 7 (attachments.py)
                              │
                     Task 8 (unit tests)
                              │
                     Task 9 (integration test)
                              │
                     Task 10 (README)
                              │
                     Task 11 (run full suite)
```

Tasks 2-7 can be done in parallel after Task 1. Tasks 8-10 depend on all tool changes being complete.
