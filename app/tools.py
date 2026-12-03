"""Fake tools over a toy corpus. Retrieval quality isn't graded; the serving shape is."""

from __future__ import annotations


def search_docs(query: str, k: int = 5) -> list[dict]:
    """BM25 over app/corpus/*.md chunked to ~500 tokens. Returns [{id, text}]."""
    raise NotImplementedError  # M5
