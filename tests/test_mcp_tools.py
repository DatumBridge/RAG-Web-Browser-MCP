"""Tool registration and fail-fast behavior of the MCP surface."""

from __future__ import annotations

import asyncio

import pytest
from starlette.testclient import TestClient

from app.capability_bind import registered_tools
from app.core.exceptions import ApifyConfigError
from app.mcp_server import browser, http_app, mcp
from app.schemas.browse import ApifyStatus, BrowseResponse


def _tools() -> dict:
    return {tool.name: tool for tool in registered_tools(mcp)}


def test_tools_declare_capabilities_and_docs():
    tools = _tools()
    assert set(tools) == {"check_apify_status", "search_web", "fetch_page"}
    for name, tool in tools.items():
        params = tool.parameters
        assert params["x-datumbridge-capabilities"] == [f"rag_web_browser.{name}"]
        docs = params["x-datumbridge-docs"]
        assert f"# {name}" in docs
        assert "apify_api_" not in docs


def test_health():
    with TestClient(http_app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["service"] == "rag-web-browser-mcp"


def test_search_tool_returns_model(monkeypatch):
    async def _fake_search(query, **_kwargs):
        assert query == "weather"
        return {
            "query": "weather",
            "mode": "search",
            "source": "apify",
            "actor": "apify/rag-web-browser",
            "actor_id": "3ox4R101TgZz67sLr",
            "results_count": 0,
            "results": [],
        }

    monkeypatch.setattr(browser, "search_web", _fake_search)
    fn = _tools()["search_web"].fn

    async def _run():
        result = await fn(query="weather")
        assert isinstance(result, BrowseResponse)
        assert result.results_count == 0

    asyncio.run(_run())


def test_check_status_tool_fails_closed(monkeypatch):
    async def _fail():
        raise ApifyConfigError("APIFY_API_TOKEN is not set")

    monkeypatch.setattr(browser, "verify_connection", _fail)
    fn = _tools()["check_apify_status"].fn

    async def _run():
        with pytest.raises(RuntimeError, match="APIFY_API_TOKEN"):
            await fn()

    asyncio.run(_run())


def test_status_model_rejects_email_shaped_extra_is_ignored():
    status = ApifyStatus.model_validate(
        {
            "status": "ok",
            "username": "datum",
            "user_id": "user-1",
            "actor": "apify/rag-web-browser",
            "actor_id": "3ox4R101TgZz67sLr",
            "message": "APIFY_API_TOKEN is valid",
            "email": "hidden@example.com",
        }
    )
    assert not hasattr(status, "email") or "email" not in status.model_dump()
