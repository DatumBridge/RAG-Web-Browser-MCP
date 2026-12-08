# System overview — RAG Web Browser MCP

`rag-web-browser-mcp` is a stateless MCP tool server. Agents use it to search Google or fetch one public page and receive cleaned text for RAG. The upstream is the Apify actor `apify/rag-web-browser` server interface.

## What changed (2026-12-08)

| Area | Change | Why | Impacted components | Risks |
|---|---|---|---|---|
| New service | Tools `check_apify_status`, `search_web`, `fetch_page` | Workflows need public web context without starting a fresh Apify actor run | Tool Registry after Setup; deployments that inject `APIFY_API_TOKEN` | Each search or fetch is a paid Apify event. Page text is untrusted. Redeploy this image, then Setup. |

## Dependencies

- FastMCP / Starlette HTTP
- Apify user API (`GET /v2/users/me`) for the token check
- `https://rag-web-browser.apify.actor/search` for browse calls
- `APIFY_API_TOKEN` (same secret name as `social-listening`)

## Risks

- Standby cold start can add latency on the first request. The HTTP client waits `request_timeout_secs` plus `RAG_WEB_BROWSER_HTTP_TIMEOUT_BUFFER_SECS` (default 45).
- Google results are US/English, which is an actor limitation.
- Large pages are clipped. Callers that need the full HTML should raise `RAG_WEB_BROWSER_MAX_CONTENT_CHARS` knowing the MCP payload grows with it.
