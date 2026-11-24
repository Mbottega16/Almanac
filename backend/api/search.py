"""Search route and sanitization utilities.

Provides input sanitization for SQLite FTS5 queries and search route helpers.
"""
from app.api.routes.resources import router, search_resources
from app.services.search import (
    build_fts_query,
    rank,
    sanitize_fts_query,
    sanitize_fts5_query,
    sanitize_query,
    tokenize,
)

__all__ = [
    "router",
    "search_resources",
    "rank",
    "sanitize_query",
    "sanitize_fts_query",
    "sanitize_fts5_query",
    "build_fts_query",
    "tokenize",
]
