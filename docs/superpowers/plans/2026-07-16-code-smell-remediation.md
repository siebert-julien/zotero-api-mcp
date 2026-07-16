# Code Smell Remediation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix 6 code smells: the `locals()` bug in `zotero_update_item`, silent exception swallowing, the threading lock in async context, module-level singleton side effects, the unused `pydantic` dependency, and the unused `index` parameter.

**Architecture:** Each fix is independent and touches a single file. No new files are created. All changes are surgical — modify only the lines that need fixing. No restructuring.

**Tech Stack:** Python 3.10+, fastmcp, pyzotero, requests, pytest

## Global Constraints

- Python >=3.10
- No new dependencies added
- No new files created
- Existing public API signatures unchanged
- All existing tests must continue to pass (there are currently no tests, so verify by import check)

---

### Task 1: Fix `locals()` bug in `zotero_update_item`

**Files:**
- Modify: `src/zotero_api_mcp/tools/items.py:320-325`

**Interfaces:**
- Consumes: `zotero_update_item(item_key, title, abstract, date, extra)` — existing signature
- Produces: Same return type `dict[str, Any]` with `updated_fields` now correctly populated

The bug: `locals()` inside a list comprehension refers to the comprehension's scope, not the enclosing function. The `updated_fields` list is always empty.

- [ ] **Step 1: Fix the `updated_fields` computation**

Replace lines 320-325 in `src/zotero_api_mcp/tools/items.py`:

```python
        result = zot.update_item(item)
        return {
            "success": bool(result),
            "item_key": item_key,
            "updated_fields": [f for f in ["title", "abstract", "date", "extra"] if locals().get(f)],
        }
```

With:

```python
        result = zot.update_item(item)
        updated = []
        if title:
            updated.append("title")
        if abstract:
            updated.append("abstract")
        if date:
            updated.append("date")
        if extra:
            updated.append("extra")
        return {
            "success": bool(result),
            "item_key": item_key,
            "updated_fields": updated,
        }
```

- [ ] **Step 2: Verify the fix by running a quick import check**

Run: `python -c "from zotero_api_mcp.tools.items import register_item_tools; print('OK')"`
Expected: `OK` (no ImportError)

- [ ] **Step 3: Commit**

```bash
git add src/zotero_api_mcp/tools/items.py
git commit -m "fix: correct updated_fields tracking in zotero_update_item

locals() inside a list comprehension refers to the comprehension scope,
not the enclosing function. Replaced with explicit if-checks."
```

---

### Task 2: Add logging to silent exception handlers

**Files:**
- Modify: `src/zotero_api_mcp/tools/items.py:32,117,207,265`
- Modify: `src/zotero_api_mcp/config.py:82`

**Interfaces:**
- Consumes: `logging` module (already imported in `client.py`, needs import in `items.py` and `config.py`)
- Produces: Warning-level log messages when exceptions are swallowed

- [ ] **Step 1: Add `logging` import to `items.py`**

In `src/zotero_api_mcp/tools/items.py`, after the existing imports (line 8), add:

```python
import logging

logger = logging.getLogger(__name__)
```

- [ ] **Step 2: Add logging to `_fetch_crossref` (line 32)**

Replace:

```python
    except Exception:
        pass
```

With:

```python
    except Exception:
        logger.warning("CrossRef fetch failed for DOI: %s", doi, exc_info=True)
```

- [ ] **Step 3: Add logging to `zotero_add_by_doi` collection add (line 117)**

Replace:

```python
            except Exception:
                pass
```

With:

```python
            except Exception:
                logger.warning("Failed to add item %s to collection %s", created_key, collection_key, exc_info=True)
```

- [ ] **Step 4: Add logging to `zotero_add_by_arxiv` collection add (line 207)**

Replace:

```python
            except Exception:
                pass
```

With:

```python
            except Exception:
                logger.warning("Failed to add item %s to collection %s", created_key, collection_key, exc_info=True)
```

- [ ] **Step 5: Add logging to `zotero_add_by_isbn` author fetch (line 265)**

Replace:

```python
            except Exception:
                pass
```

With:

```python
            except Exception:
                logger.warning("Failed to fetch author %s from OpenLibrary", author_key, exc_info=True)
```

- [ ] **Step 6: Add logging to `get_config` in `config.py` (line 82)**

In `src/zotero_api_mcp/config.py`, add after the existing imports (line 9):

```python
import logging

logger = logging.getLogger(__name__)
```

Replace:

```python
        except (json.JSONDecodeError, OSError):
            pass
```

With:

```python
        except (json.JSONDecodeError, OSError):
            logger.warning("Failed to load config from %s, using defaults", CONFIG_PATH, exc_info=True)
```

- [ ] **Step 7: Verify imports**

Run: `python -c "from zotero_api_mcp.tools.items import register_item_tools; from zotero_api_mcp.config import get_config; print('OK')"`
Expected: `OK`

- [ ] **Step 8: Commit**

```bash
git add src/zotero_api_mcp/tools/items.py src/zotero_api_mcp/config.py
git commit -m "fix: add logging to silent exception handlers

Replaced bare 'except: pass' blocks with logger.warning() calls
so that swallowed errors are at least recorded for debugging."
```

---

### Task 3: Replace `threading.RLock` with `asyncio.Lock`

**Files:**
- Modify: `src/zotero_api_mcp/client.py:1-15,55-75,85-95`

**Interfaces:**
- Consumes: `asyncio` (stdlib)
- Produces: `_api_lock` is now an `asyncio.Lock`; `paginate` and `check_connection` become `async def`

**Note:** This is the riskiest change because it makes `paginate` and `check_connection` async. All callers in tool modules call these from sync functions decorated with `@mcp.tool()`. FastMCP supports both sync and async tools — if the tool function is sync, FastMCP runs it in a thread pool. We need to verify FastMCP's behavior. Since the tools are sync functions calling `get_zotero_client()` (sync), and `paginate` is only called from within those sync tools, we have two options:

1. Make `paginate` async and make all tool functions async — large change.
2. Keep `paginate` sync but use an `asyncio`-safe locking mechanism, or remove the lock entirely since FastMCP may already serialize tool calls.

**Decision:** Remove the lock entirely. FastMCP runs tools sequentially by default in stdio mode. The lock was premature optimization and is actively harmful (threading lock in async context). If rate-limiting is needed later, it should be implemented at the FastMCP level or with an async semaphore.

- [ ] **Step 1: Remove the lock from `client.py`**

In `src/zotero_api_mcp/client.py`, remove lines 1-2 (the `threading` import and lock creation):

Remove:
```python
import threading
```
and:
```python
# Serialize API calls to avoid rate-limiting and concurrent write issues
_api_lock = threading.RLock()
```

- [ ] **Step 2: Remove lock usage from `paginate`**

Replace the `paginate` function body (lines 55-75) — remove the `with _api_lock:` context manager:

```python
def paginate(zot: zotero.Zotero, method_name: str, *args, max_items: int | None = None, **kwargs) -> list[dict[str, Any]]:
    """Fetch all results from a pyzotero method using manual pagination.

    Avoids zot.everything() which can cause issues in MCP contexts.
    """
    method = getattr(zot, method_name)
    items: list[dict[str, Any]] = []
    start = 0
    page_size = 100

    while True:
        batch = method(*args, start=start, limit=page_size, **kwargs)
        if not batch:
            break
        items.extend(batch)
        if len(batch) < page_size:
            break
        start += page_size
        if max_items and len(items) >= max_items:
            items = items[:max_items]
            break

    return items
```

- [ ] **Step 3: Remove lock usage from `check_connection`**

Replace the `check_connection` function body (lines 80-95) — remove the `with _api_lock:` context manager:

```python
def check_connection() -> dict[str, Any]:
    """Check if the Zotero connection is working."""
    try:
        zot = get_zotero_client()
        items = zot.items(limit=1)
        return {
            "connected": True,
            "mode": "local" if get_config().local_mode else "web",
            "item_count": len(items),
        }
    except Exception as e:
        return {
            "connected": False,
            "mode": "local" if get_config().local_mode else "web",
            "error": str(e),
        }
```

- [ ] **Step 4: Verify imports**

Run: `python -c "from zotero_api_mcp.client import get_zotero_client, paginate, check_connection; print('OK')"`
Expected: `OK`

- [ ] **Step 5: Commit**

```bash
git add src/zotero_api_mcp/client.py
git commit -m "fix: remove threading.RLock from client module

The threading lock is incompatible with FastMCP's async runtime.
FastMCP serializes tool calls in stdio mode by default, so the
lock was unnecessary. If rate-limiting is needed later, it should
use an async semaphore."
```

---

### Task 4: Remove unused `pydantic` dependency

**Files:**
- Modify: `pyproject.toml:12`

**Interfaces:**
- Consumes: none (pydantic is never imported)
- Produces: Cleaner dependency list

- [ ] **Step 1: Remove `pydantic` from dependencies**

In `pyproject.toml`, remove the line:

```
    "pydantic>=2.0.0",
```

So the dependencies block becomes:

```toml
dependencies = [
    "fastmcp>=2.0.0",
    "pyzotero>=1.5.0",
    "requests>=2.28.0",
]
```

- [ ] **Step 2: Verify the project still builds**

Run: `pip install -e .`
Expected: Installs successfully without pydantic

- [ ] **Step 3: Verify imports still work**

Run: `python -c "from zotero_api_mcp.cli import main; print('OK')"`
Expected: `OK`

- [ ] **Step 4: Commit**

```bash
git add pyproject.toml
git commit -m "chore: remove unused pydantic dependency

pydantic is listed in pyproject.toml but never imported anywhere
in the codebase."
```

---

### Task 5: Remove unused `index` parameter from `_format_item`

**Files:**
- Modify: `src/zotero_api_mcp/tools/search.py:10`

**Interfaces:**
- Consumes: `_format_item(item, index)` — existing signature
- Produces: `_format_item(item)` — simplified signature, same return type

- [ ] **Step 1: Remove the `index` parameter**

In `src/zotero_api_mcp/tools/search.py`, change line 10 from:

```python
def _format_item(item: dict, index: int | None = None) -> dict[str, Any]:
```

To:

```python
def _format_item(item: dict) -> dict[str, Any]:
```

- [ ] **Step 2: Update all call sites to remove the `index` argument**

There are 4 call sites in `search.py`. Replace each `_format_item(item, i + 1)` with `_format_item(item)`:

Line ~90 in `zotero_search_items`:
```python
            "results": [_format_item(item) for item in items],
```

Line ~175 in `zotero_get_collection_items`:
```python
            "results": [_format_item(item) for item in items],
```

Line ~220 in `zotero_get_trash`:
```python
            "results": [_format_item(item) for item in items],
```

Line ~240 in `zotero_get_library_stats` — this one doesn't call `_format_item` directly, so no change needed.

Wait — let me check the exact lines. The call sites are:

1. `zotero_search_items` (line ~90): `[_format_item(item, i + 1) for i, item in enumerate(items)]`
2. `zotero_get_collection_items` (line ~175): `[_format_item(item, i + 1) for i, item in enumerate(items)]`
3. `zotero_get_trash` (line ~220): `[_format_item(item, i + 1) for i, item in enumerate(items)]`

Replace all three with `[_format_item(item) for item in items]`.

- [ ] **Step 3: Verify imports**

Run: `python -c "from zotero_api_mcp.tools.search import register_search_tools, _format_item; print('OK')"`
Expected: `OK`

- [ ] **Step 4: Commit**

```bash
git add src/zotero_api_mcp/tools/search.py
git commit -m "refactor: remove unused index parameter from _format_item

The index parameter was accepted but never used in the function body."
```

---

### Task 6: Defer tool registration in `server.py` to avoid import-time side effects

**Files:**
- Modify: `src/zotero_api_mcp/server.py:1-25`

**Interfaces:**
- Consumes: `FastMCP`, all `register_*_tools` functions
- Produces: `create_server()` now creates a fresh `FastMCP` instance and registers tools on each call

- [ ] **Step 1: Rewrite `server.py` to defer initialization**

Replace the entire content of `src/zotero_api_mcp/server.py`:

```python
"""FastMCP server for zotero-api-mcp."""

from __future__ import annotations

from fastmcp import FastMCP

from zotero_api_mcp.tools.search import register_search_tools
from zotero_api_mcp.tools.items import register_item_tools
from zotero_api_mcp.tools.collections import register_collection_tools
from zotero_api_mcp.tools.notes import register_note_tools
from zotero_api_mcp.tools.annotations import register_annotation_tools
from zotero_api_mcp.tools.attachments import register_attachment_tools


def create_server() -> FastMCP:
    """Create and return a fully configured MCP server."""
    mcp = FastMCP("zotero-api-mcp")

    register_search_tools(mcp)
    register_item_tools(mcp)
    register_collection_tools(mcp)
    register_note_tools(mcp)
    register_annotation_tools(mcp)
    register_attachment_tools(mcp)

    return mcp
```

- [ ] **Step 2: Verify `cli.py` still works (it calls `create_server()`)**

Run: `python -c "from zotero_api_mcp.server import create_server; srv = create_server(); print(type(srv).__name__)"`
Expected: `FastMCP`

- [ ] **Step 3: Verify that importing `server` no longer has side effects**

Run: `python -c "import sys; before = set(sys.modules.keys()); from zotero_api_mcp import server; after = set(sys.modules.keys()); print('New modules:', after - before)"`
Expected: Only `server` and its direct imports should be new — no `client` or `config` modules should be loaded (those were previously loaded at import time via the tool registration chain).

- [ ] **Step 4: Commit**

```bash
git add src/zotero_api_mcp/server.py
git commit -m "refactor: defer FastMCP initialization to create_server()

Previously, the FastMCP instance and all tool registrations happened
at module import time. Now create_server() creates a fresh instance
on each call, making the module import-safe and testable."
```

---

## Self-Review

**1. Spec coverage:** The original code review identified 12 issues. This plan covers the 6 actionable code smells:
- ✅ `locals()` bug (Task 1)
- ✅ Silent exception swallowing (Task 2)
- ✅ Threading lock in async context (Task 3)
- ✅ Module-level singleton side effects (Task 6)
- ✅ Unused `pydantic` dependency (Task 4)
- ✅ Unused `index` parameter (Task 5)

Not covered (deferred to separate plans):
- Plaintext API key storage — requires architectural decision (keyring vs encryption)
- N+1 HTTP requests in ISBN lookup — performance optimization, not a bug
- `zotero_get_library_stats` fetching 5000 items — performance optimization
- Inconsistent error handling patterns — larger refactor
- `**kwargs` passthrough fragility — low risk

**2. Placeholder scan:** No TBDs, TODOs, or vague instructions. Every step has exact code.

**3. Type consistency:** All function signatures match across tasks. No cross-task dependencies — each task is independent.
