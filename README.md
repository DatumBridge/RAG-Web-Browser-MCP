# RAG Web Browser MCP

MCP tool server for the Apify actor [apify/rag-web-browser](https://apify.com/apify/rag-web-browser) (`3ox4R101TgZz67sLr`). It calls the actor **Server** interface (`https://rag-web-browser.apify.actor/search`) with `APIFY_API_TOKEN`, the same environment variable social-listening uses.

The token is sent as `Authorization: Bearer`. It is not a tool argument and it is not placed on the query string.

## Tools

| Tool | Purpose |
|---|---|
| `check_apify_status` | Confirm the token with Apify `/v2/users/me`. No scrape. |
| `search_web` | Google keywords, then cleaned content from the top results (1–10). |
| `fetch_page` | One public http(s) URL. |

Page `markdown`, `text`, and `html` are untrusted web content. A missing or rejected token is a tool error. An empty `results` list means the search succeeded.

## Run locally

```bash
cd mcp/rag-web-browser-mcp
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements_mcp.txt -r requirements_dev.txt
cp .env.example .env
# set APIFY_API_TOKEN
uvicorn app.mcp_server:http_app --host 0.0.0.0 --port 8000
# curl -s localhost:8000/health
pytest -q
```

## Docker

```bash
docker build -t rag-web-browser-mcp .
docker run --rm -p 8000:8000 -e APIFY_API_TOKEN apify_api_... rag-web-browser-mcp
```

Do not bake the token into the image. Inject it at runtime, the same way as `social-listening`.

## Registry

Publish as **RAG Web Browser MCP** / host `rag-web-browser-mcp`. `mcpServer` id: `rag-web-browser`. No vault inject: the deployment secret is `APIFY_API_TOKEN`. After deploy, run Tool Registry Setup so `x-datumbridge-docs` is copied onto each tool.

## Out of scope

Actor batch runs (`actor.call`), Facebook crawling, and storing pages. Those stay in social-listening or a later store if a workflow needs them.
