"""Tool error mapping and secret redaction. Importable without FastMCP."""

from __future__ import annotations

import re

from app.core.exceptions import (
    ApifyAuthError,
    ApifyConfigError,
    ApifyInputError,
    AppError,
    BrowseValidationError,
    ExternalServiceError,
)

_TOKEN_PREFIX = re.compile(r"apify_api_[A-Za-z0-9]+", re.IGNORECASE)
_BEARER = re.compile(r"Bearer\s+\S+", re.IGNORECASE)
_TOKEN_QUERY = re.compile(r"(token=)[^&\s]+", re.IGNORECASE)


def sanitize_error_detail(exc: BaseException) -> str:
    """Short operator detail with token material removed."""
    text = str(exc)
    text = _TOKEN_PREFIX.sub("[REDACTED_TOKEN]", text)
    text = _BEARER.sub("Bearer [REDACTED]", text)
    text = _TOKEN_QUERY.sub(r"\1[REDACTED]", text)
    if len(text) > 200:
        text = text[:200] + "…"
    return text


def raise_tool_error(exc: Exception) -> None:
    """Surface config and Apify failures as MCP tool errors, not empty payloads."""
    if isinstance(
        exc,
        (
            ApifyConfigError,
            ApifyAuthError,
            ApifyInputError,
            BrowseValidationError,
            ExternalServiceError,
            AppError,
        ),
    ):
        raise RuntimeError(str(exc)) from exc
    raise exc
