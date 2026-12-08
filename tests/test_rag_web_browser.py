"""Unit tests for the RAG Web Browser client. No live Apify calls."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from app.core.errors import raise_tool_error, sanitize_error_detail
from app.core.exceptions import (
    ApifyAuthError,
    ApifyConfigError,
    ApifyInputError,
    BrowseValidationError,
    ExternalServiceError,
)
from app.services.rag_web_browser import RagWebBrowserService, strip_url_secrets


def _service(handler, token: str = "apify_api_TESTTOKEN123") -> RagWebBrowserService:
    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport)
    return RagWebBrowserService(api_token=token, client=client)


def test_missing_token_raises(monkeypatch):
    monkeypatch.delenv("APIFY_API_TOKEN", raising=False)
    service = RagWebBrowserService(api_token=None)
    with pytest.raises(ApifyConfigError, match="APIFY_API_TOKEN"):
        service._token()


def test_empty_explicit_token_raises():
    service = RagWebBrowserService(api_token="  ")
    with pytest.raises(ApifyConfigError, match="APIFY_API_TOKEN"):
        service._token()


def test_lazy_token_from_env(monkeypatch):
    monkeypatch.delenv("APIFY_API_TOKEN", raising=False)
    service = RagWebBrowserService(api_token=None)
    monkeypatch.setenv("APIFY_API_TOKEN", "apify_api_FROMENV123")
    assert service._token() == "apify_api_FROMENV123"


def test_sanitize_redacts_token_bearer_and_query():
    detail = sanitize_error_detail(
        Exception("bad apify_api_ABCDEFG123 and Bearer sk-live-secret token=supersecret")
    )
    assert "apify_api_ABCDEFG" not in detail
    assert "sk-live-secret" not in detail
    assert "supersecret" not in detail
    assert "[REDACTED_TOKEN]" in detail
    assert "Bearer [REDACTED]" in detail
    assert "token=[REDACTED]" in detail


def test_raise_tool_error_wraps_config_and_rethrows_unexpected():
    with pytest.raises(RuntimeError, match="APIFY_API_TOKEN"):
        raise_tool_error(ApifyConfigError("APIFY_API_TOKEN is not set"))
    with pytest.raises(ValueError, match="boom"):
        raise_tool_error(ValueError("boom"))


def test_strip_url_secrets_removes_userinfo_and_token_query():
    cleaned = strip_url_secrets("https://user:pw@example.com/a?token=secret&q=1")
    assert "user" not in cleaned
    assert "secret" not in cleaned
    assert cleaned.startswith("https://example.com/a?")
    assert "q=1" in cleaned


def test_search_sends_bearer_not_query_token():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["query"] = request.url.params.get("query")
        seen["max"] = request.url.params.get("maxResults")
        seen["formats"] = request.url.params.get("outputFormats")
        return httpx.Response(
            200,
            json=[
                {
                    "crawl": {"httpStatusCode": 200, "httpStatusMessage": "OK"},
                    "searchResult": {
                        "title": "Example",
                        "description": "A page",
                        "url": "https://example.com/doc",
                    },
                    "metadata": {
                        "title": "Example",
                        "description": "A page",
                        "url": "https://example.com/doc",
                        "languageCode": "en",
                    },
                    "markdown": "# Example",
                    "links": [{"url": "https://example.com/pricing?token=drop", "text": "Pricing"}],
                }
            ],
        )

    service = _service(handler)

    async def _run():
        result = await service.search_web(
            "rag pipelines",
            max_results=2,
            output_formats=["markdown", "links"],
            scraping_tool="raw-http",
            request_timeout_secs=30,
        )
        assert result["results_count"] == 1
        assert result["mode"] == "search"
        assert result["source"] == "apify"
        assert result["actor_id"] == "3ox4R101TgZz67sLr"
        assert result["results"][0]["markdown"] == "# Example"
        assert result["results"][0]["http_status_code"] == 200
        assert "token" not in result["results"][0]["links"][0]["url"]

    asyncio.run(_run())
    assert seen["auth"] == "Bearer apify_api_TESTTOKEN123"
    assert "apify_api_TESTTOKEN123" not in seen["url"]
    assert "token=" not in seen["url"]
    assert seen["query"] == "rag pipelines"
    assert seen["max"] == "2"
    assert seen["formats"] == "markdown,links"


def test_search_scrubs_token_pasted_into_query():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["query"] = request.url.params.get("query")
        return httpx.Response(200, json=[])

    service = _service(handler)

    async def _run():
        result = await service.search_web("docs apify_api_SECRETVALUE12345 now")
        assert result["results_count"] == 0
        assert result["results"] == []

    asyncio.run(_run())
    assert "SECRETVALUE" not in seen["query"]
    assert "[REDACTED_TOKEN]" in seen["query"]


def test_search_rejects_url_and_empty_query():
    service = RagWebBrowserService(api_token="apify_api_TESTTOKEN123")

    async def _run():
        with pytest.raises(BrowseValidationError, match="fetch_page"):
            await service.search_web("https://example.com/docs")
        with pytest.raises(BrowseValidationError, match="query is required"):
            await service.search_web("   ")

    asyncio.run(_run())


def test_fetch_page_rejects_private_and_non_http():
    service = RagWebBrowserService(api_token="apify_api_TESTTOKEN123")

    async def _run():
        with pytest.raises(BrowseValidationError, match="public"):
            await service.fetch_page("http://127.0.0.1/admin")
        with pytest.raises(BrowseValidationError, match="http or https"):
            await service.fetch_page("file:///etc/passwd")

    asyncio.run(_run())


def test_fetch_page_omits_max_results_and_strips_secret_query():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["query"] = request.url.params.get("query")
        seen["max"] = request.url.params.get("maxResults")
        return httpx.Response(
            200,
            json=[
                {
                    "metadata": {"url": "https://example.com/a", "title": "A"},
                    "markdown": "hello",
                    "crawl": {"httpStatusCode": 200, "httpStatusMessage": "OK"},
                }
            ],
        )

    service = _service(handler)

    async def _run():
        result = await service.fetch_page("https://example.com/a?token=sekret&id=9")
        assert result["mode"] == "url"
        assert result["results"][0]["title"] == "A"

    asyncio.run(_run())
    assert seen["query"] == "https://example.com/a?id=9"
    assert seen["max"] is None
    assert "sekret" not in seen["query"]


def test_content_is_truncated(monkeypatch):
    monkeypatch.setenv("RAG_WEB_BROWSER_MAX_CONTENT_CHARS", "1000")

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[{"markdown": "y" * 1200, "metadata": {"url": "https://example.com"}}],
        )

    service = _service(handler)

    async def _run():
        result = await service.search_web("topic")
        page = result["results"][0]
        assert page["content_truncated"] is True
        assert page["markdown"].startswith("y" * 1000)
        assert page["markdown"].endswith("[truncated]")

    asyncio.run(_run())


def test_auth_failure_is_not_an_empty_result():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401,
            json={"error": {"message": "User was not found or authentication token is not valid"}},
        )

    service = _service(handler)

    async def _run():
        with pytest.raises(ApifyAuthError, match="rejected the API token"):
            await service.search_web("brand")

    asyncio.run(_run())


def test_actor_400_is_input_error():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"errorMessage": "The `query` parameter must be provided"})

    service = _service(handler)

    async def _run():
        with pytest.raises(ApifyInputError, match="rejected the request"):
            await service.search_web("ok query")

    asyncio.run(_run())


def test_actor_503_is_external():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"errorMessage": "Run is shutting down"})

    service = _service(handler)

    async def _run():
        with pytest.raises(ExternalServiceError, match="HTTP 503"):
            await service.search_web("ok query")

    asyncio.run(_run())


def test_timeout_is_external():
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("timed out")

    service = _service(handler)

    async def _run():
        with pytest.raises(ExternalServiceError, match="timed out"):
            await service.search_web("ok query")

    asyncio.run(_run())


def test_verify_connection_returns_username_not_email():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v2/users/me"
        assert "apify_api_TESTTOKEN123" not in str(request.url)
        return httpx.Response(
            200,
            json={"data": {"id": "user-1", "username": "datum", "email": "hidden@example.com"}},
        )

    service = _service(handler)

    async def _run():
        status = await service.verify_connection()
        assert status["status"] == "ok"
        assert status["username"] == "datum"
        assert status["user_id"] == "user-1"
        assert "email" not in status
        assert "hidden@example.com" not in str(status)

    asyncio.run(_run())


def test_verify_connection_auth_failure():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"error": {"message": "Forbidden"}})

    service = _service(handler)

    async def _run():
        with pytest.raises(ApifyAuthError):
            await service.verify_connection()

    asyncio.run(_run())
