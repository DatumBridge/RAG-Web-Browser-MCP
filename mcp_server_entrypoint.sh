#!/bin/sh
# Local HTTP entry. Docker uses the same uvicorn target.
cd "$(dirname "$0")"
exec uvicorn app.mcp_server:http_app --host 0.0.0.0 --port "${PORT:-8000}"
