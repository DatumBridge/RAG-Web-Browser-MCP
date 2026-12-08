# API — RAG Web Browser MCP

HTTP surface for platform clients. Tool bodies are the MCP `tools/call` arguments, not REST resources.

## `GET /health`

No auth. Response `200`:

```json
{"status": "ok", "service": "rag-web-browser-mcp"}
```

This does not check Apify.

## `POST /mcp`

Streamable HTTP, protocol baseline `2024-11-05` as implemented by FastMCP.

| Method | Session | Result |
|---|---|---|
| `initialize` | sets `Mcp-Session-Id` | server name `rag-web-browser` |
| `tools/list` | required | `check_apify_status`, `search_web`, `fetch_page` |
| `tools/call` | required | `content` plus `isError` when the tool raises |
| unknown method | | JSON-RPC `-32601` |

Advertised capabilities are tools only.

## `check_apify_status`

No arguments.

Success:

```json
{
  "status": "ok",
  "username": "datum",
  "user_id": "user-1",
  "actor": "apify/rag-web-browser",
  "actor_id": "3ox4R101TgZz67sLr",
  "message": "APIFY_API_TOKEN is valid"
}
```

Errors (tool `isError`, not an empty object): missing token, HTTP 401/403.

## `search_web`

| Field | Required | Notes |
|---|---|---|
| `query` | yes | Keywords. An `http(s)` URL is rejected. |
| `max_results` | no | Integer 1–10, default 3. |
| `output_formats` | no | Array of `text`, `markdown`, `html`, `links`. Default `["markdown"]`. |
| `scraping_tool` | no | `browser-playwright` or `raw-http`. Default `browser-playwright`. |
| `request_timeout_secs` | no | Integer 10–90, default 40. |
| `dynamic_content_wait_secs` | no | Integer ≥ 1 and less than the request timeout. |

Success body: `BrowseResponse` (`query`, `mode: "search"`, `source: "apify"`, `actor`, `actor_id`, `results_count`, `results[]`).

Each result: `url`, `title`, `description`, `markdown`, `text`, `html`, `links[]`, `http_status_code`, `http_status_message`, `language_code`, `content_truncated`.

## `fetch_page`

Same as `search_web` except the required field is `url` (public `http` or `https`) and there is no `max_results`. `mode` is `"url"`. `query` in the response is the URL after secret query keys were removed.

## Tool errors

| Condition | Retry |
|---|---|
| Missing `APIFY_API_TOKEN` | After the secret is set and the process restarted |
| HTTP 401 / 403 | After the token is replaced |
| HTTP 400 or local validation | No, until the arguments change |
| HTTP 429 / 5xx / timeout | Yes, once |

The token value is not part of the error text.
