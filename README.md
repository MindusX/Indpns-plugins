---
title: File Studio
emoji: 📄
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
---

# File Studio — give your AI models the power to create real files

AI models write text. Businesses need **files**: a PDF quote, a Word contract, an Excel budget with formulas, a PowerPoint deck, a chart.
File Studio is a self-hosted plugin that lets **any AI model or agent** create and read those files, through three doors:

| Door | For | Auth |
|---|---|---|
| **MCP server** (stdio) | Claude Desktop, Cursor, any MCP client | local process |
| **MCP over HTTP** (`POST /mcp`) + **REST API** (`POST /tools/<name>`) | agents, MCP clients that accept bearer tokens, your own code | `Authorization: Bearer <key>` |
| **In-process adapter** (`mindus/`) | Flask chat apps with function-calling (ready for Mindus Forge format) | your app's users |

## 8 tools
`create_document` (PDF / DOCX / HTML / MD from Markdown, with tables, lists, code, embedded charts) · `create_spreadsheet` (XLSX with real formulas, or CSV) ·
`create_presentation` (PPTX 16:9, notes, chart images) · `create_chart` (bar, hbar, line, pie, scatter → PNG) · `read_file` (PDF, DOCX, XLSX, PPTX, CSV, text) ·
`list_files` · `get_file_link` · `delete_file`.

## Security by design
- Per-key private storage, random file ids, HMAC-signed **expiring** download links (default 24 h), quotas (files, MB), rate limit.
- No remote fetching at all (images only from files created here) → no SSRF.
- Excel formulas: external links / `WEBSERVICE` / `EXEC` / DDE blocked; CSV formula-injection neutralised.
- Extracted text is flagged as untrusted data (prompt-injection reminder to the model).
- Server refuses every request until `API_KEYS` is set. Downloads are `attachment` + `nosniff`.

## Quick start
```bash
pip install -r requirements.txt
export API_KEYS="me:$(python -c 'import secrets;print(secrets.token_urlsafe(32))')" SIGNING_SECRET=change-me PUBLIC_URL=http://localhost:8000
gunicorn wsgi:app -b 0.0.0.0:8000
curl -X POST localhost:8000/tools/create_document -H "Authorization: Bearer <key>" -H "Content-Type: application/json" \
     -d '{"title":"Hello","content":"# Hi\n\n| a | b |\n|---|---|\n| 1 | 2 |"}'
```
Tests: `pip install pytest && pytest` (35 tests).

## Claude Desktop (stdio)
```json
{ "mcpServers": { "file-studio": { "command": "python", "args": ["-m", "filestudio"],
  "cwd": "/path/to/file-studio", "env": { "STORAGE_DIR": "/path/to/output" } } } }
```
Files are written to `STORAGE_DIR`; the tool result gives the local path.

## Other models (OpenAI-style function calling)
`GET /manifest.json` returns the tool definitions ready to paste in a `tools=[...]` array; call `POST /tools/<name>` with the arguments the model produced.
`GET /openapi.json` is available for GPT Actions / OpenAPI-based agents.

## Mindus Forge
See `INTEGRATION_MINDUS.md`.

## Honest limits
- Remote "custom connectors" in claude.ai require OAuth; this version uses bearer keys (works with API clients, Claude Desktop via stdio, Mindus). OAuth is not included.
- Storage is a local disk: on Render free, files vanish on redeploy (links expire in 24 h anyway). Use a disk or S3 for durable files.
- PDF layout is deliberately simple and clean (no custom page templates). Spreadsheet formulas are stored, not calculated, until opened in Excel/LibreOffice.
- No OCR: scanned PDFs return no text.

License: see LICENSE.txt (DejaVu fonts: DEJAVU-LICENSE.txt).
