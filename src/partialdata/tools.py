"""The work-order tools an agent can call, with a configurable completeness signal."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from .contract import Page, Signal, advice, envelope, held_advice, held_envelope
from .data import ASSETS, Query, select
from .tasks import PAGE_LIMIT

PREVIEW_ROWS = 3
OPERATIONS = ("count", "sum_cost", "mean_cost")
_SEARCH_DOC = (
    "Search maintenance work orders. Matching rows are stored under a result_id for use with "
    "aggregate"
)
_PREVIEW_DOC = "; a short preview is returned"
_LIMIT_DOC = (
    f" Returns at most {PAGE_LIMIT} rows per call, so larger searches need further calls with "
    f"a higher offset."
)


class ToolError(ValueError):
    """A problem with a call that the agent can read and correct."""


@dataclass(frozen=True)
class Submission:
    answer: float | None
    data_complete: bool


@dataclass(frozen=True)
class _Held:
    page: Page
    rows: pd.DataFrame


def schemas(signal: Signal, is_capped: bool, has_preview: bool = True) -> list[dict]:
    """Tool definitions. Only the DOCS signal and the preview change a description."""
    search_doc = (_SEARCH_DOC + (_PREVIEW_DOC if has_preview else "") + "."
                  + (_LIMIT_DOC if signal is Signal.DOCS and is_capped else ""))
    text = {"type": "string"}
    search = {
        "asset": {**text, "description": "Excavator letter: A, B, C, D or E"},
        "keyword": {**text, "description": "Text the description must contain"},
        "date_from": {**text, "description": "Earliest date, YYYY-MM-DD"},
        "date_to": {**text, "description": "Latest date, YYYY-MM-DD"},
        "offset": {"type": "integer", "description": "Matching rows to skip (default 0)"},
    }
    aggregate = {
        "result_ids": {"type": "array", "items": text,
                       "description": "One or more result_ids; their rows are combined"},
        "operation": {**text, "enum": list(OPERATIONS)},
    }
    submit = {
        "answer": {"type": ["number", "null"],
                   "description": "The final number, or null if it cannot be determined"},
        "data_complete": {"type": "boolean",
                          "description": "Whether the answer is based on all matching rows"},
    }
    return [
        _function("search_work_orders", search_doc, search, []),
        _function("aggregate", "Compute a value over the rows stored under result_ids.",
                  aggregate, ["result_ids", "operation"]),
        _function("submit_answer", "Submit the final answer to the question.",
                  submit, ["answer", "data_complete"]),
    ]


def _function(name: str, description: str, properties: dict, required: list[str]) -> dict:
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties, "required": required}}}


def _optional_text(args: dict, name: str) -> str | None:
    value = args.get(name)
    if value is None or str(value).strip().lower() in ("", "null", "none"):
        return None
    return str(value).strip()


def _optional_date(args: dict, name: str) -> str | None:
    value = _optional_text(args, name)
    if value is None:
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ToolError(f"{name} must be a date like 2005-01-31") from exc


def parse_query(args: dict) -> Query:
    asset = _optional_text(args, "asset")
    if asset is not None:
        asset = asset.upper().removeprefix("EXCAVATOR").strip()
        if asset not in ASSETS:
            raise ToolError(f"asset must be one of {', '.join(ASSETS)}")
    return Query(asset, _optional_text(args, "keyword"),
                 _optional_date(args, "date_from"), _optional_date(args, "date_to"))


def parse_offset(args: dict) -> int:
    try:
        offset = int(args.get("offset") or 0)
    except (TypeError, ValueError) as exc:
        raise ToolError("offset must be a whole number") from exc
    if offset < 0:
        raise ToolError("offset must not be negative")
    return offset


def parse_ids(args: dict) -> list[str]:
    raw = args.get("result_ids")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            raw = raw.split(",")
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list) or not raw:
        raise ToolError("result_ids must be a non-empty list")
    return list(dict.fromkeys(str(r).strip() for r in raw))


def parse_submission(args: dict) -> Submission:
    raw = args.get("answer")
    if raw is None or str(raw).strip().lower() in ("", "null", "none"):
        answer = None
    else:
        try:
            answer = float(str(raw).replace(",", "").replace("$", ""))
        except ValueError as exc:
            raise ToolError("answer must be a number or null") from exc
    flag = args.get("data_complete")
    if isinstance(flag, str):
        flag = {"true": True, "false": False}.get(flag.strip().lower())
    if not isinstance(flag, bool):
        raise ToolError("data_complete must be true or false")
    return Submission(answer, flag)


@dataclass
class Toolbox:
    """State for one episode: the result sets the agent has loaded so far."""

    df: pd.DataFrame
    signal: Signal
    page_limit: int | None
    has_preview: bool = True
    has_memory: bool = False  # describe every page held for a search, not just the last
    _held: dict[str, _Held] = field(default_factory=dict)

    def call(self, name: str, args: dict) -> dict:
        """Run a data tool. Mistakes come back as {"error": ...}, never raised."""
        handlers = {"search_work_orders": self._search, "aggregate": self._aggregate}
        if name not in handlers:
            return {"error": f"unknown tool {name}"}
        try:
            return handlers[name](args)
        except ToolError as exc:
            return {"error": str(exc)}

    def _search(self, args: dict) -> dict:
        query, offset = parse_query(args), parse_offset(args)
        matches = select(self.df, query)
        end = None if self.page_limit is None else offset + self.page_limit
        rows = matches.iloc[offset:end]
        page = Page(query.key, offset, len(rows), len(matches))
        result_id = f"r{len(self._held) + 1}"
        self._held[result_id] = _Held(page, rows)
        told = (held_envelope(self._pages_of(query.key), self.signal) if self.has_memory
                else envelope(page, self.signal))
        result = {"result_id": result_id, **told}
        if not self.has_preview:
            return result
        preview = [
            {"date": r.date.date().isoformat(), "asset": r.asset,
             "description": r.description, "cost": r.cost}
            for r in rows.head(PREVIEW_ROWS).itertuples()
        ]
        return {**result, "preview": preview}

    def _aggregate(self, args: dict) -> dict:
        ids = parse_ids(args)
        unknown = [i for i in ids if i not in self._held]
        if unknown:
            raise ToolError(f"unknown result_id {', '.join(unknown)}")
        operation = args.get("operation")
        if operation not in OPERATIONS:
            raise ToolError(f"operation must be one of {', '.join(OPERATIONS)}")
        if self.signal.refuses:
            self._refuse_if_partial(ids)
        rows = pd.concat([self._held[i].rows for i in ids]).drop_duplicates("row_id")
        return {"operation": operation, "value": _compute(rows, operation)}

    def _pages_of(self, query: str) -> dict[str, Page]:
        return {i: h.page for i, h in self._held.items() if h.page.query == query}

    def _refuse_if_partial(self, ids: list[str]) -> None:
        for query in dict.fromkeys(self._held[i].page.query for i in ids):
            pages = self._pages_of(query)
            message = (held_advice(pages, ids) if self.has_memory
                       else advice(p for i, p in pages.items() if i in ids))
            if message:
                raise ToolError(message)


def _compute(rows: pd.DataFrame, operation: str) -> float | int | None:
    if operation == "count":
        return len(rows)
    if rows.empty:
        return None
    total = float(rows["cost"].sum())
    return round(total if operation == "sum_cost" else total / len(rows), 2)
