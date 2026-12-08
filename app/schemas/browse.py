"""Normalized RAG Web Browser payloads. Field names are snake_case for MCP callers."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class PageLink(BaseModel):
    url: str
    text: Optional[str] = None


class PageResult(BaseModel):
    url: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    markdown: Optional[str] = None
    text: Optional[str] = None
    html: Optional[str] = None
    links: list[PageLink] = Field(default_factory=list)
    http_status_code: Optional[int] = None
    http_status_message: Optional[str] = None
    language_code: Optional[str] = None
    content_truncated: bool = False


class BrowseResponse(BaseModel):
    query: str
    mode: Literal["search", "url"]
    source: Literal["apify"] = "apify"
    actor: str
    actor_id: str
    results_count: int
    results: list[PageResult]


class ApifyStatus(BaseModel):
    status: Literal["ok"]
    username: str
    user_id: Optional[str] = None
    actor: str
    actor_id: str
    message: str
