"""Completeness contract for tools that return rows to an LLM agent.

A paginated tool that returns its first page without saying so hands the agent
a result that looks whole. This module gives such a tool a small, dependency-free
vocabulary for saying how much of the matching data was returned, and a gate
that refuses to compute on an incomplete set.
"""
from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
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
    BOTH = "both"            # warn in the result, refuse if the warning is ignored
    FLAG_GATE = "flag-gate"  # flag in the result, refuse if the flag is ignored

    @property
    def refuses(self) -> bool:
        """Whether computing on a partial set is refused."""
        return self in (Signal.GATE, Signal.BOTH, Signal.FLAG_GATE)

    @property
    def shown(self) -> Signal:
        """What a search result itself carries."""
        plain = (Signal.DOCS, Signal.GATE)
        combined = {Signal.BOTH: Signal.WARN, Signal.FLAG_GATE: Signal.FLAG}
        return Signal.NONE if self in plain else combined.get(self, self)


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
    """Fields to merge into a tool result so the agent can see its completeness.

    Describes this page alone. `held_envelope` describes everything loaded so far.
    """
    shown = signal.shown
    if shown is Signal.NONE:
        return {}
    counts: dict[str, object] = {"rows_loaded": page.loaded, "rows_matched": page.matched}
    if shown is Signal.COUNTS:
        return counts
    # A later page is judged on whether anything remains after it.
    flagged = {**counts, "complete": page.end >= page.matched}
    if shown is Signal.FLAG or flagged["complete"]:
        return flagged
    # One page cannot know what else is held, so it reports only what lies after it.
    seen = Page(page.query, 0, page.end, page.matched)
    return {**flagged, "warning": advice([seen])}


def _coverage(held: Mapping[str, Page]) -> tuple[list[str], int]:
    """(result_ids that each add rows, in row order; distinct rows they hold)."""
    ids: list[str] = []
    rows = end = 0
    for result_id, page in sorted(held.items(), key=lambda item: item[1].offset):
        added = page.end - max(end, page.offset)
        if added > 0:
            ids.append(result_id)
            rows += added
            end = page.end
    return ids or list(held)[:1], rows


def held_advice(held: Mapping[str, Page], passed: Collection[str] | None = None) -> str | None:
    """What to do next, given every page held for one search.

    `passed` are the result_ids the agent wants to compute on (default: all it holds).
    None means they cover every matching row. An agent is never asked to load a page it holds.
    """
    chosen = {i: p for i, p in held.items() if passed is None or i in passed}
    if missing_from(chosen.values()) is None:
        return None
    matched = max(p.matched for p in held.values())
    ids, rows = _coverage(held)
    gap = missing_from(held.values())
    if gap is None:
        return (f"Partial result: {_coverage(chosen)[1]} of {matched} matching rows are in "
                f"{', '.join(chosen)}. The rest are already loaded: pass {', '.join(ids)} together.")
    return (f"Partial result: {rows} of {matched} matching rows are loaded, in {', '.join(ids)}. "
            f"Load the rest with offset={gap}, then pass every page's result_id together.")


def held_envelope(held: Mapping[str, Page], signal: Signal) -> dict[str, object]:
    """Like `envelope`, but for every page of one search loaded so far.

    A skipped page keeps `complete` false, and the result_ids to combine are named.
    """
    shown = signal.shown
    if shown is Signal.NONE:
        return {}
    ids, rows = _coverage(held)
    matched = max(p.matched for p in held.values())
    counts: dict[str, object] = {"rows_loaded": rows, "rows_matched": matched}
    if shown is Signal.COUNTS:
        return counts
    warning = held_advice(held)
    flagged = {**counts, "complete": warning is None, "result_ids": ids}
    if shown is Signal.FLAG:
        return flagged
    if warning:
        return {**flagged, "warning": warning}
    if len(ids) == 1:
        return flagged
    return {**flagged, "note": f"All {matched} matching rows are loaded. "
                               f"Pass {', '.join(ids)} together."}
