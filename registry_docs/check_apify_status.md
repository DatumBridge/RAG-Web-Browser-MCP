# check_apify_status

Verify `APIFY_API_TOKEN` is configured and accepted by Apify. Call this first when `search_web` or `fetch_page` fails. The response does not include the token or the account email.

## Parameters

| Name | Required | Meaning |
|---|---|---|
| — | — | This call takes no arguments. |

## Cases

### Token is valid

Input:

```json
{}
```

Output:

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

### Token is missing

The tool fails. It does not return an empty page list.

Output is a tool error whose message contains `APIFY_API_TOKEN is not set`.
