# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.0.1] - 2025-07-17

### Added
- Initial release
- 22 MCP tools covering the full Zotero API surface
- Local API support (`ZOTERO_LOCAL=true`) — no API key needed
- Web API support with interactive setup wizard
- Full CRUD: create items by DOI, arXiv, ISBN; update metadata; delete to trash
- Collections: create, add/remove items, search
- Notes & Annotations: read, create
- Attachments: add files or URLs, read metadata
- Library management: stats, trash, groups, tags
- Secure by default: API key stored with `SecretStr`, XML parsing via `defusedxml`
- Configuration via `.env` file with `ZOTERO_` prefix, `pydantic-settings`
- CLI: `zotero-api-mcp serve` and `zotero-api-mcp setup`
- CI/CD: GitHub Actions for testing (Python 3.12–3.14) and PyPI publishing
- Local tooling: `just`, `tox`, `bump-my-version`

[0.0.1]: https://github.com/siebert-julien/zotero-api-mcp/releases/tag/0.0.1
