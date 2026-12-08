# Component diagram — RAG Web Browser MCP

```text
Agent / Tool Registry
        │  POST /mcp  (initialize, tools/list, tools/call)
        ▼
rag-web-browser-mcp
  app/mcp_server.py          tools + GET /health
  app/services/rag_web_browser.py
        │  Authorization: Bearer APIFY_API_TOKEN
        ├─ GET api.apify.com/v2/users/me          check_apify_status
        └─ GET rag-web-browser.apify.actor/search search_web, fetch_page
```

The process does not open a database and does not call other DatumBridge services.
