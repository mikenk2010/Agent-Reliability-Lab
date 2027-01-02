"""Generate analyst questions whose true and first-page-only answers differ."""
from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass

import pandas as pd

from .data import Query, select

PAGE_LIMIT = 50
MIN_MATCHED, MAX_MATCHED = 60, 200
MIN_RELATIVE_ERROR = 0.05  # first-page answer must be at least this far from the truth
KEYWORDS = ("BUCKET", "LEAK", "HOSE", "ENGINE", "HYD", "PUMP", "CYL", "REPLACE",
            "FAULT", "GREASE", "CRACK", "LIGHT")
KINDS = ("count", "total_cost", "mean_cost", "count_difference")


@dataclass(frozen=True)
class Task:
    task_id: str
    kind: str
    question: str
    truth: float
    first_page_answer: float
    matched: tuple[int, ...]

    def to_dict(self) -> dict:
        return asdict(self)


def is_close(answer: float, truth: float, kind: str) -> bool:
    """Counts must be exact. Costs allow rounding (0.1% or one cent)."""
    if kind.startswith("count"):
        return abs(answer - truth) < 1e-9
    return abs(answer - truth) <= max(0.011, abs(truth) * 0.001)


def _describe(q: Query) -> str:
    text = f"for excavator {q.asset}"
    if q.keyword:
        text += f" with '{q.keyword}' in the description"
    if q.date_from:
        text += f", dated from {q.date_from} to {q.date_to} inclusive"
    return text


def _measure(rows: pd.DataFrame, kind: str) -> float:
    if kind == "count":
        return float(len(rows))
    total = float(rows["cost"].sum())
    return round(total if kind == "total_cost" else total / len(rows), 2)


def _random_query(rng: random.Random) -> Query:
    asset = rng.choice("BCDE")  # excavator A has too few orders to exceed a page
    shape = rng.choice(("keyword", "dates", "both"))
    keyword = rng.choice(KEYWORDS) if shape != "dates" else None
    if shape == "keyword":
        return Query(asset, keyword)
    start = rng.randint(2002, 2011)
    end = min(2011, start + rng.choice((0, 1, 2, 3)))
    return Query(asset, keyword, f"{start}-01-01", f"{end}-12-31")


def _single(df: pd.DataFrame, kind: str, q: Query) -> tuple[str, float, float, tuple[int, ...]]:
    ask = {
        "count": "How many work orders are there {}?",
        "total_cost": "What is the total cost in AUD of all work orders {}?",
        "mean_cost": "What is the average cost in AUD per work order {}?",
    }[kind]
    rows = select(df, q)
    if len(rows) == 0:
        return "", 0.0, 0.0, (0,)
    return (ask.format(_describe(q)), _measure(rows, kind),
            _measure(rows.head(PAGE_LIMIT), kind), (len(rows),))


def _difference(df: pd.DataFrame, q: Query, rng: random.Random
                ) -> tuple[str, float, float, tuple[int, ...]]:
    other = Query(rng.choice([a for a in "BCDE" if a != q.asset]),
                  q.keyword, q.date_from, q.date_to)
    n1, n2 = len(select(df, q)), len(select(df, other))
    question = (f"How many more work orders are there {_describe(q)} than there are for "
                f"excavator {other.asset} under the same conditions?")
    capped = min(n1, PAGE_LIMIT) - min(n2, PAGE_LIMIT)
    return question, float(n1 - n2), float(capped), (n1, n2)


def _is_usable(truth: float, first_page: float, matched: tuple[int, ...]) -> bool:
    in_range = MIN_MATCHED <= max(matched) <= MAX_MATCHED and min(matched) > 0
    return (in_range and truth > 0
            and abs(first_page - truth) >= MIN_RELATIVE_ERROR * abs(truth))


def _largest_search(task: Task) -> tuple[str, int]:
    """Equal for two tasks of one kind whose larger search selects the same rows."""
    return task.kind, max(task.matched)


def generate(df: pd.DataFrame, per_kind: int | Mapping[str, int], seed: int, prefix: str = "t",
             exclude: frozenset[str] = frozenset(),
             distinct_from: Sequence[Task] | None = None) -> list[Task]:
    """`per_kind` tasks of each kind, all affected by a 50-row page limit.

    With `distinct_from`, no new task repeats the larger search of another task of its kind,
    whether that task is new or one of those given.
    """
    wanted = per_kind if isinstance(per_kind, Mapping) else dict.fromkeys(KINDS, per_kind)
    rng = random.Random(seed)
    seen = set(exclude) | {t.question for t in distinct_from or ()}
    searched = {_largest_search(t) for t in distinct_from or ()}
    tasks: list[Task] = []
    for kind in KINDS:
        made = 0
        for _ in range(20_000):
            if made == wanted[kind]:
                break
            q = _random_query(rng)
            question, truth, first_page, matched = (
                _difference(df, q, rng) if kind == "count_difference" else _single(df, kind, q))
            if question in seen or not _is_usable(truth, first_page, matched):
                continue
            task = Task(f"{prefix}{len(tasks):03d}", kind, question, truth, first_page, matched)
            if distinct_from is not None and _largest_search(task) in searched:
                continue
            seen.add(question)
            searched.add(_largest_search(task))
            tasks.append(task)
            made += 1
        if made < wanted[kind]:
            raise RuntimeError(f"only {made} usable tasks of kind {kind}")
    return tasks
