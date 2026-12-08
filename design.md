# Design — RAG Web Browser MCP

## Class

Python **tool-server**. It does not relay to an edge device.

## Decision

Call actor `apify/rag-web-browser` (`3ox4R101TgZz67sLr`) through its Server interface:

`GET https://rag-web-browser.apify.actor/search`

Auth matches social-listening’s token source (`APIFY_API_TOKEN`) and fail-fast behavior, but the transport is the Server tab the operator linked (`build=version-1`), not `ApifyClient.actor().call()`. Apify charges server-interface traffic per search/fetch event and skips the actor-start fee. A fresh actor run also waits for a container, which is the wrong latency for an agent tool.

The standby hostname serves whatever build is selected on the Server tab. This process does not pass a build id.

## Tools

- `check_apify_status` — `GET https://api.apify.com/v2/users/me`. Returns username and user id only.
- `search_web` — keywords. A bare `http(s)` URL is rejected so the agent uses `fetch_page`.
- `fetch_page` — one public URL. `maxResults` is omitted because the actor ignores it for a URL.

`outputFormats` is sent as a comma-separated query value because that is how the actor’s `parseParameters` reads the field. Booleans are not sent: the actor leaves query-string `"false"` as a truthy string.

## Boundaries

- Token in the `Authorization` header only.
- Queries and URLs are scrubbed of `apify_api_` material and secret query keys before they leave the process.
- Private, loopback, and `.local` / `.internal` hosts are rejected locally. The actor runs in Apify’s network, so those addresses are not the caller’s machines.
- Markdown, text, and HTML are clipped (`RAG_WEB_BROWSER_MAX_CONTENT_CHARS`, default 20000, floor 1000).
- No database. Each call is stateless.

## Non-goals

Proxy group overrides, `debugMode`, and batch actor runs. Defaults stay on the actor except `scrapingTool=browser-playwright`, which this server sends explicitly so JavaScript pages work without depending on a schema default change.
