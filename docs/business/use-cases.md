# Use cases — RAG Web Browser MCP

| Case | Tool | Needs |
|---|---|---|
| Token diagnostics | `check_apify_status` | `APIFY_API_TOKEN` |
| Fresh facts for an answer | `search_web` | Keywords |
| Read a page the user linked | `fetch_page` | Public URL |
| Restrict a search to one site | `search_web` | `site:example.com` in `query` |

The server does not crawl Facebook, watch social accounts, or keep a corpus. Social listening stays on `social-listening`. A durable knowledge index stays on the RAG catalog.
