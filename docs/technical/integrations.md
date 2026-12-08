# Integrations — RAG Web Browser MCP

## Apify user API

- `GET https://api.apify.com/v2/users/me`
- Header: `Authorization: Bearer <APIFY_API_TOKEN>`
- Used only by `check_apify_status`

## RAG Web Browser server interface

- Actor: `apify/rag-web-browser`
- Actor id: `3ox4R101TgZz67sLr`
- `GET {RAG_WEB_BROWSER_BASE_URL}/search`
- Default base URL: `https://rag-web-browser.apify.actor` (Server tab, build `version-1` in Apify Console)
- Header: `Authorization: Bearer <APIFY_API_TOKEN>`
- Query fields sent: `query`, `outputFormats` (comma-separated), `scrapingTool`, `requestTimeoutSecs`, and for search `maxResults`. Optional `dynamicContentWaitSecs`.
- Success body: JSON array of page objects (`metadata`, `searchResult`, `crawl`, `markdown`, `text`, `html`, `links`).
- Actor error body: `{ "errorMessage": "..." }` with HTTP 400, 500, or 503.

The platform removes the bearer token before the actor process sees the request. This server still never puts the token in the URL.

## DatumBridge

- Same `APIFY_API_TOKEN` contract as `mcp/social-listening`.
- No credential vault inject. The token is a deployment secret.
- Tool Registry reads `x-datumbridge-capabilities` and `x-datumbridge-docs` from `tools/list`.
