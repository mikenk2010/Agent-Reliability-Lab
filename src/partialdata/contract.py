"""Completeness contract for tools that return rows to an LLM agent.

A paginated tool that returns its first page without saying so hands the agent
a result that looks whole. This module gives such a tool a small, dependency-free
vocabulary for saying how much of the matching data was returned, and a gate
that refuses to compute on an incomplete set.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum


class Signal(StrEnum):
    """How the tool tells the agent that a result is partial, weakest first."""

    NONE = "none"      # rows only
    DOCS = "docs"      # page limit stated in the tool description, not in the result
    COUNTS = "counts"  # result carries rows_loaded and rows_matched
    FLAG = "flag"      # counts, plus complete: true/false
    WARN = "warn"      # flag, plus a sentence saying what to do
    GATE = "gate"      # plain result; computing on a partial set is refused


@dataclass(frozen=True)
class Page:
    """One page of a query result: rows [offset, offset + loaded) of `matched`."""

    query: str
    offset: int
    loaded: int
    matched: int

    def __post_init__(self) -> None:
        if min(self.offset, self.loaded, self.matched) < 0:
            raise ValueError("offset, loaded and matched must be non-negative")

    @property
    def end(self) -> int:
        return self.offset + self.loaded


def missing_from(pages: Iterable[Page]) -> int | None:
    """First row index not covered by `pages` of one query, or None if complete."""
    ordered = sorted(pages, key=lambda p: p.offset)
    if not ordered:
        raise ValueError("at least one page is required")
    covered = 0
    for page in ordered:
        if page.offset > covered:
            break
        covered = max(covered, page.end)
    return covered if covered < max(p.matched for p in ordered) else None


def advice(pages: Iterable[Page]) -> str | None:
    """Plain-language statement of what is missing and how to get it."""
    held = list(pages)
    gap = missing_from(held)
    if gap is None:
        return None
    loaded = sum(p.loaded for p in held)
    matched = max(p.matched for p in held)
    return (
        f"Partial result: {loaded} of {matched} matching rows are loaded. "
        f"Load the rest with offset={gap}, then pass every page's result_id together."
    )


def envelope(page: Page, signal: Signal) -> dict[str, object]:
    """Fields to merge into a tool result so the agent can see its completeness."""
    if signal in (Signal.NONE, Signal.DOCS, Signal.GATE):
        return {}
    counts: dict[str, object] = {"rows_loaded": page.loaded, "rows_matched": page.matched}
    if signal is Signal.COUNTS:
        return counts
    # A later page is judged on whether anything remains after it.
    flagged = {**counts, "complete": page.end >= page.matched}
    if signal is Signal.FLAG or flagged["complete"]:
        return flagged
    # One page cannot know what else is held, so it reports only what lies after it.
    seen = Page(page.query, 0, page.end, page.matched)
    return {**flagged, "warning": advice([seen])}
