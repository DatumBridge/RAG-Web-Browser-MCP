"""Call the apify/rag-web-browser Server interface.

The Server tab (standby) answers HTTP GET /search. The token is sent as
``Authorization: Bearer``, never as a query parameter. A missing or rejected
token raises; it does not look like an empty search.
"""

from __future__ import annotations

import ipaddress
import os
import re
from typing import Any, Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import httpx
from dotenv import load_dotenv
from loguru import logger

from app.core.errors import sanitize_error_detail
from app.core.exceptions import (
    ApifyAuthError,
    ApifyConfigError,
    ApifyInputError,
    BrowseValidationError,
    ExternalServiceError,
)

load_dotenv()

ACTOR_ID = "3ox4R101TgZz67sLr"
ACTOR_NAME = "apify/rag-web-browser"
DEFAULT_BASE_URL = "https://rag-web-browser.apify.actor"
DEFAULT_API_BASE = "https://api.apify.com"
ALLOWED_FORMATS = ("text", "markdown", "html", "links")
ALLOWED_TOOLS = ("browser-playwright", "raw-http")
_MAX_QUERY_CHARS = 400
_MAX_LINKS = 40
_SECRET_QUERY_KEYS = {
    "access_token",
    "api_key",
    "apikey",
    "auth",
    "authorization",
    "key",
    "password",
    "secret",
    "sig",
    "signature",
    "token",
}
_TOKEN_IN_TEXT = re.compile(r"apify_api_[A-Za-z0-9]+", re.IGNORECASE)


def scrub_secret_text(value: str) -> str:
    """Remove Apify token prefixes before a string is sent upstream or logged."""
    return _TOKEN_IN_TEXT.sub("[REDACTED_TOKEN]", value)


def strip_url_secrets(url: str) -> str:
    """Drop userinfo and common secret query keys. The page URL itself is kept."""
    parsed = urlparse(url.strip())
    host = parsed.hostname or ""
    if parsed.port:
        host = f"{host}:{parsed.port}"
    netloc = host if (parsed.username or parsed.password) else parsed.netloc
    pairs = [
        (key, item)
        for key, item in parse_qsl(parsed.query, keep_blank_values=True)
        if key.lower() not in _SECRET_QUERY_KEYS
    ]
    return urlunparse(parsed._replace(netloc=netloc, query=urlencode(pairs)))


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        logger.warning(f"Ignoring non-integer {name}={raw!r}; using {default}")
        return default


def _blocked_host(hostname: str) -> bool:
    host = hostname.lower().rstrip(".")
    if host in {"localhost", "metadata.google.internal"} or host.endswith((".local", ".internal")):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _validate_search_query(query: str) -> str:
    cleaned = scrub_secret_text((query or "").strip())
    if not cleaned:
        raise BrowseValidationError("query is required")
    if len(cleaned) > _MAX_QUERY_CHARS:
        raise BrowseValidationError(f"query must be at most {_MAX_QUERY_CHARS} characters")
    parsed = urlparse(cleaned)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        raise BrowseValidationError(
            "query is a URL. Call fetch_page with that URL instead of search_web."
        )
    return cleaned


def _validate_page_url(url: str) -> str:
    cleaned = strip_url_secrets(scrub_secret_text((url or "").strip()))
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise BrowseValidationError("url must be an http or https URL")
    if _blocked_host(parsed.hostname):
        raise BrowseValidationError("url must be a public http or https address")
    return cleaned


def _validate_formats(output_formats: Optional[list[str] | str]) -> list[str]:
    if output_formats is None:
        return ["markdown"]
    if isinstance(output_formats, str):
        output_formats = [part.strip() for part in output_formats.split(",") if part.strip()]
    if not output_formats:
        raise BrowseValidationError("output_formats must include at least one of text, markdown, html, links")
    unknown = [item for item in output_formats if item not in ALLOWED_FORMATS]
    if unknown:
        raise BrowseValidationError(
            "output_formats may only contain text, markdown, html, or links"
        )
    # Preserve order, drop duplicates.
    seen: list[str] = []
    for item in output_formats:
        if item not in seen:
            seen.append(item)
    return seen


def _validate_tool(scraping_tool: Optional[str]) -> str:
    tool = scraping_tool or "browser-playwright"
    if tool not in ALLOWED_TOOLS:
        raise BrowseValidationError("scraping_tool must be browser-playwright or raw-http")
    return tool


def _validate_timeout(request_timeout_secs: Optional[int]) -> int:
    value = 40 if request_timeout_secs is None else int(request_timeout_secs)
    if value < 10 or value > 90:
        raise BrowseValidationError("request_timeout_secs must be between 10 and 90")
    return value


def _validate_wait(dynamic_content_wait_secs: Optional[int], request_timeout_secs: int) -> Optional[int]:
    if dynamic_content_wait_secs is None:
        return None
    value = int(dynamic_content_wait_secs)
    if value < 1 or value >= request_timeout_secs:
        raise BrowseValidationError(
            "dynamic_content_wait_secs must be at least 1 and less than request_timeout_secs"
        )
    return value


def _validate_max_results(max_results: Optional[int]) -> int:
    value = 3 if max_results is None else int(max_results)
    if value < 1 or value > 10:
        raise BrowseValidationError("max_results must be between 1 and 10")
    return value


def _clip(value: Any, limit: int) -> tuple[Optional[str], bool]:
    if not isinstance(value, str) or not value:
        return None, False
    if len(value) <= limit:
        return value, False
    return value[:limit] + "\n\n[truncated]", True


def _links(raw: Any) -> list[dict[str, Optional[str]]]:
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Optional[str]]] = []
    for item in raw[:_MAX_LINKS]:
        if isinstance(item, str) and item:
            out.append({"url": strip_url_secrets(item)[:2000], "text": None})
            continue
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        if not isinstance(url, str) or not url:
            continue
        text = item.get("text") if isinstance(item.get("text"), str) else None
        if text and len(text) > 200:
            text = text[:200]
        out.append({"url": strip_url_secrets(url)[:2000], "text": text})
    return out


def _normalize_item(item: dict[str, Any], limit: int) -> dict[str, Any]:
    metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
    search_result = item.get("searchResult") if isinstance(item.get("searchResult"), dict) else {}
    crawl = item.get("crawl") if isinstance(item.get("crawl"), dict) else {}
    markdown, markdown_cut = _clip(item.get("markdown"), limit)
    text, text_cut = _clip(item.get("text"), limit)
    html, html_cut = _clip(item.get("html"), limit)
    url = metadata.get("url") or search_result.get("url")
    if isinstance(url, str):
        url = strip_url_secrets(url)
    else:
        url = None
    title = metadata.get("title") or search_result.get("title")
    description = metadata.get("description") or search_result.get("description")
    status_code = crawl.get("httpStatusCode")
    return {
        "url": url,
        "title": title if isinstance(title, str) else None,
        "description": description if isinstance(description, str) else None,
        "markdown": markdown,
        "text": text,
        "html": html,
        "links": _links(item.get("links")),
        "http_status_code": status_code if isinstance(status_code, int) else None,
        "http_status_message": crawl.get("httpStatusMessage")
        if isinstance(crawl.get("httpStatusMessage"), str)
        else None,
        "language_code": metadata.get("languageCode")
        if isinstance(metadata.get("languageCode"), str)
        else None,
        "content_truncated": markdown_cut or text_cut or html_cut,
    }


def _error_message(response: httpx.Response) -> str:
    detail = ""
    try:
        body = response.json()
    except ValueError:
        body = None
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(body.get("errorMessage"), str):
            detail = body["errorMessage"]
        elif isinstance(error, dict) and isinstance(error.get("message"), str):
            detail = error["message"]
        elif isinstance(body.get("message"), str):
            detail = body["message"]
    if not detail:
        detail = (response.text or "")[:200]
    return sanitize_error_detail(Exception(detail))


class RagWebBrowserService:
    """HTTP client for token checks and the actor /search endpoint."""

    def __init__(
        self,
        api_token: Optional[str] = None,
        client: Optional[httpx.AsyncClient] = None,
    ):
        # None means "read APIFY_API_TOKEN at call time". A string, including "", is explicit.
        self._api_token = api_token
        self._client = client

    def _token(self) -> str:
        token = self._api_token if self._api_token is not None else os.getenv("APIFY_API_TOKEN")
        token = (token or "").strip()
        if not token:
            raise ApifyConfigError(
                "APIFY_API_TOKEN is not set. Set it in rag-web-browser-mcp .env or deployment "
                "secrets, then restart the MCP server. Get a token at "
                "https://console.apify.com/account/integrations"
            )
        return token

    def _base_url(self) -> str:
        return (os.getenv("RAG_WEB_BROWSER_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")

    def _api_base(self) -> str:
        return (os.getenv("APIFY_API_BASE_URL") or DEFAULT_API_BASE).rstrip("/")

    def _max_content_chars(self) -> int:
        return max(1000, _env_int("RAG_WEB_BROWSER_MAX_CONTENT_CHARS", 20000))

    def _http_buffer(self) -> float:
        return float(max(5, _env_int("RAG_WEB_BROWSER_HTTP_TIMEOUT_BUFFER_SECS", 45)))

    async def _send(
        self,
        method: str,
        url: str,
        *,
        params: Optional[dict[str, str]],
        timeout: float,
    ) -> httpx.Response:
        token = self._token()
        if params and any(str(key).lower() == "token" for key in params):
            raise ApifyConfigError("Refusing to send APIFY_API_TOKEN as a query parameter")
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        }
        try:
            if self._client is not None:
                return await self._client.request(
                    method, url, params=params, headers=headers, timeout=timeout
                )
            async with httpx.AsyncClient(timeout=timeout) as client:
                return await client.request(method, url, params=params, headers=headers)
        except httpx.TimeoutException as exc:
            raise ExternalServiceError(
                f"Apify rag-web-browser timed out after {timeout:.0f}s. "
                f"Detail: {sanitize_error_detail(exc)}"
            ) from exc
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                f"Apify rag-web-browser request failed. Detail: {sanitize_error_detail(exc)}"
            ) from exc

    def _raise_for_status(self, response: httpx.Response, action: str) -> None:
        if response.status_code < 400:
            return
        detail = _error_message(response)
        if response.status_code in (401, 403):
            raise ApifyAuthError(
                "Apify rejected the API token during "
                f"{action}. Check APIFY_API_TOKEN (invalid, expired, or revoked). Detail: {detail}"
            )
        if response.status_code == 400:
            raise ApifyInputError(f"Apify rag-web-browser rejected the request. Detail: {detail}")
        raise ExternalServiceError(
            f"Apify rag-web-browser {action} failed (HTTP {response.status_code}). Detail: {detail}"
        )

    async def verify_connection(self) -> dict[str, Any]:
        """Validate APIFY_API_TOKEN against Apify's user API. Does not return the token or email."""
        response = await self._send(
            "GET",
            f"{self._api_base()}/v2/users/me",
            params=None,
            timeout=20,
        )
        self._raise_for_status(response, "token verification")
        try:
            body = response.json()
        except ValueError as exc:
            raise ExternalServiceError("Apify user API returned a non-JSON body") from exc
        data = body.get("data") if isinstance(body, dict) else None
        if not isinstance(data, dict):
            data = body if isinstance(body, dict) else {}
        username = data.get("username") or data.get("id") or "unknown"
        logger.info(f"Apify token verified for user={username}")
        return {
            "status": "ok",
            "username": str(username),
            "user_id": data.get("id"),
            "actor": ACTOR_NAME,
            "actor_id": ACTOR_ID,
            "message": "APIFY_API_TOKEN is valid",
        }

    async def search_web(
        self,
        query: str,
        *,
        max_results: Optional[int] = 3,
        output_formats: Optional[list[str] | str] = None,
        scraping_tool: Optional[str] = "browser-playwright",
        request_timeout_secs: Optional[int] = 40,
        dynamic_content_wait_secs: Optional[int] = None,
    ) -> dict[str, Any]:
        cleaned = _validate_search_query(query)
        return await self._browse(
            cleaned,
            mode="search",
            max_results=max_results,
            output_formats=output_formats,
            scraping_tool=scraping_tool,
            request_timeout_secs=request_timeout_secs,
            dynamic_content_wait_secs=dynamic_content_wait_secs,
        )

    async def fetch_page(
        self,
        url: str,
        *,
        output_formats: Optional[list[str] | str] = None,
        scraping_tool: Optional[str] = "browser-playwright",
        request_timeout_secs: Optional[int] = 40,
        dynamic_content_wait_secs: Optional[int] = None,
    ) -> dict[str, Any]:
        cleaned = _validate_page_url(url)
        return await self._browse(
            cleaned,
            mode="url",
            max_results=None,
            output_formats=output_formats,
            scraping_tool=scraping_tool,
            request_timeout_secs=request_timeout_secs,
            dynamic_content_wait_secs=dynamic_content_wait_secs,
        )

    async def _browse(
        self,
        query: str,
        *,
        mode: str,
        max_results: Optional[int],
        output_formats: Optional[list[str] | str],
        scraping_tool: Optional[str],
        request_timeout_secs: Optional[int],
        dynamic_content_wait_secs: Optional[int],
    ) -> dict[str, Any]:
        formats = _validate_formats(output_formats)
        tool = _validate_tool(scraping_tool)
        timeout_secs = _validate_timeout(request_timeout_secs)
        wait = _validate_wait(dynamic_content_wait_secs, timeout_secs)
        limit = _validate_max_results(max_results) if mode == "search" else None
        params: dict[str, str] = {
            "query": query,
            "outputFormats": ",".join(formats),
            "scrapingTool": tool,
            "requestTimeoutSecs": str(timeout_secs),
        }
        if limit is not None:
            params["maxResults"] = str(limit)
        if wait is not None:
            params["dynamicContentWaitSecs"] = str(wait)

        http_timeout = timeout_secs + self._http_buffer()
        logger.info(
            f"rag-web-browser mode={mode} timeout_secs={timeout_secs} "
            f"max_results={limit} scraping_tool={tool}"
        )
        response = await self._send(
            "GET",
            f"{self._base_url()}/search",
            params=params,
            timeout=http_timeout,
        )
        self._raise_for_status(response, mode)
        try:
            body = response.json()
        except ValueError as exc:
            raise ExternalServiceError("Apify rag-web-browser returned a non-JSON body") from exc
        if isinstance(body, dict) and body.get("errorMessage"):
            raise ExternalServiceError(
                "Apify rag-web-browser "
                f"{mode} failed. Detail: {sanitize_error_detail(Exception(str(body.get('errorMessage'))))}"
            )
        if not isinstance(body, list):
            raise ExternalServiceError("Apify rag-web-browser returned an unexpected payload")
        results = [
            _normalize_item(item, self._max_content_chars())
            for item in body
            if isinstance(item, dict)
        ]
        return {
            "query": query,
            "mode": mode,
            "source": "apify",
            "actor": ACTOR_NAME,
            "actor_id": ACTOR_ID,
            "results_count": len(results),
            "results": results,
        }
