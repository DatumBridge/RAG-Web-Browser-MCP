class AppError(Exception):
    """Base error for this MCP server."""


class ExternalServiceError(AppError):
    """Apify or the RAG Web Browser server failed in a way the caller may retry."""


class AuthenticationError(AppError):
    """Authentication failed."""


class ApifyConfigError(AuthenticationError):
    """APIFY_API_TOKEN is missing."""


class ApifyAuthError(AuthenticationError):
    """Apify rejected the API token (invalid, expired, or revoked)."""


class ApifyInputError(AppError):
    """The actor rejected the query (HTTP 400). Do not retry the same input."""


class BrowseValidationError(AppError):
    """Caller input that must not be sent to Apify."""
