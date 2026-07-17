# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| Latest release | ✅ |
| Older releases | ❌ |

Only the latest published version receives security updates.

## Reporting a Vulnerability

**Do not open a public issue for security vulnerabilities.**

Instead, report them privately via GitHub Security Advisories:

1. Go to [Security → Advisories](https://github.com/siebert-julien/zotero-api-mcp/security/advisories)
2. Click **New draft security advisory**
3. Describe the vulnerability in detail

You can also email [julien.siebert@iese.fraunhofer.de](mailto:julien.siebert@iese.fraunhofer.de) with `[SECURITY]` in the subject line.

### What to Include

- Description of the vulnerability
- Steps to reproduce
- Affected versions
- Potential impact
- Suggested fix (if any)

### Response Timeline

- **Acknowledgment**: within 48 hours
- **Assessment**: within 5 business days
- **Fix release**: depends on severity; critical issues prioritized

## Security Practices

This project follows these security practices:

- **API keys**: stored using `pydantic.SecretStr` — never logged or exposed in error messages
- **XML parsing**: uses `defusedxml` to prevent billion laughs / XXE attacks
- **Dependencies**: pinned with minimum versions, scanned by Dependabot
- **No eval/exec**: no dynamic code execution
- **Input validation**: all MCP tool parameters validated via Pydantic models

## Scope

The security policy covers:
- The `zotero-api-mcp` Python package
- This GitHub repository

It does **not** cover:
- The Zotero API itself (report those to [Zotero](https://www.zotero.org/))
- Third-party MCP clients (VS Code, Claude Desktop, etc.)
