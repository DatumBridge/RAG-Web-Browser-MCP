# Configuration — RAG Web Browser MCP

Copy `.env.example` to `.env` for local runs. Production injects the same variables. Never commit a real token.

## `APIFY_API_TOKEN` (required for every tool)

1. Open [Apify Integrations](https://console.apify.com/account/integrations).
2. Create an API token. A scoped token that can call this actor is enough.
3. Set it on the `rag-web-browser-mcp` deployment, the same way `social-listening` receives `APIFY_API_TOKEN`.

```text
check_apify_status
→ { "status": "ok", "username": "...", "message": "APIFY_API_TOKEN is valid" }
```

The value is not a tool parameter.

## Optional

| Variable | Default | Meaning |
|---|---|---|
| `RAG_WEB_BROWSER_BASE_URL` | `https://rag-web-browser.apify.actor` | Server-interface origin. No trailing path. |
| `APIFY_API_BASE_URL` | `https://api.apify.com` | Token check only. |
| `RAG_WEB_BROWSER_MAX_CONTENT_CHARS` | `20000` | Clip per text field. Values under 1000 are raised to 1000. |
| `RAG_WEB_BROWSER_HTTP_TIMEOUT_BUFFER_SECS` | `45` | Added to `request_timeout_secs` for the HTTP client. Floor 5. |
| `PORT` | `8000` | Local entry script. The image listens on 8000. |

The Server tab build (`version-1`) is selected in Apify Console. Changing it there changes what this base URL runs. This service has no build-id setting.

## Troubleshooting

| Symptom | Cause |
|---|---|
| `APIFY_API_TOKEN is not set` | Env missing in the process |
| Token rejected | Invalid, expired, or revoked token |
| Timeout on the first call | Standby cold start. Raise the buffer if it persists |
| `query is a URL` | Call `fetch_page` |
| `url must be a public http or https address` | Scheme or host was rejected locally |
