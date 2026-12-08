# Workflows — RAG Web Browser MCP

## Confirm the token

1. Set `APIFY_API_TOKEN` on the deployment (same secret social-listening uses).
2. Call `check_apify_status`.
3. Expect `status: ok` and a username. Do not continue to search when this call errors.

## Answer from the public web

1. Call `search_web` with the user’s keywords and `max_results` 3 unless they asked for more (still at most 10).
2. Read `results[].markdown` (and `url` / `title`) as source material.
3. If the user already has a page URL, call `fetch_page` instead of putting that URL in `search_web`.

## Static page, lower latency

Pass `scraping_tool=raw-http` when the site does not need JavaScript. Leave the default `browser-playwright` for pages that render in the browser.

## Failure

| Symptom | Next step |
|---|---|
| `APIFY_API_TOKEN is not set` | Inject the env and restart. |
| Token rejected | Rotate the token in Apify Console and update the secret. |
| HTTP 503 or timeout | Retry once. Standby may be cold-starting or shutting down. |
| HTTP 400 | Change the query or URL. Do not retry the same input. |
| `results_count: 0` | The search ran. Broaden the keywords. |
