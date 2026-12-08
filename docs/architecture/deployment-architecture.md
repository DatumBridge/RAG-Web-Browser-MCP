# Deployment — RAG Web Browser MCP

## Runtime

- Image: Python 3.11, non-root `appuser`, `GET /health` on port 8000.
- MCP entry: `POST /mcp` via `uvicorn app.mcp_server:http_app`.
- One stateless replica is enough. Extra replicas do not share memory because there is nothing to share.
- Inject `APIFY_API_TOKEN` from the same secret store used by `social-listening`. Do not put it in the image or in tool arguments.

## Registry

- Service id: `rag-web-browser-mcp`
- `mcpServer`: `rag-web-browser`
- Base URL: this service’s `/mcp`
- No vault provider. Setup copies `registry_docs/*.md` onto the tool Docs field.

## Rollback

Remove the Tool Registry server or point the host back to the previous image. In-flight calls have no local state to migrate.
