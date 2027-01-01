"""Compare the study without a preview with the first one, as fixed in its protocol."""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .analyse import (
    behaviour,
    behaviour_table,
    check_complete,
    contrast_table,
    contrasts,
    join_tables,
    matrix,
    model_table,
    outcome_table,
    pooled,
    rates,
    read_episodes,
)
from .experiment import ROOT, STUDIES
from .figures import draw_comparison, draw_outcomes
from .stats import holm, paired_difference, sign_flip_p

MISLED, LARGE = "ministral-3:8b", "qwen3:14b"
MIN_CONTROL_CORRECT = 32      # of 40
MAX_REVIEW_HARM = 0.10
MIN_SILENT_WITHOUT_SIGNAL = 0.80
MIN_REPEATED = 65             # of 72
CLEAR_STEPS = (("silent", "counts - none"), ("silent", "flag - counts"),
               ("correct", "warn - flag"), ("correct", "gate - warn"))


@dataclass(frozen=True)
class Prediction:
    text: str
    found: str
    held: bool


def _review_effect(df: pd.DataFrame):
    correct = df["outcome"] == "correct"
    return matrix(df, "whole-review", correct) - matrix(df, "whole-none", correct)


def between(first: pd.DataFrame, second: pd.DataFrame) -> pd.DataFrame:
    """The three planned comparisons, second study minus first, Holm-adjusted together."""
    if set(first["task_id"]) != set(second["task_id"]):
        raise ValueError("the studies must use the same questions")

    def one_model(df: pd.DataFrame):
        part = df[df["model"] == MISLED]
        return matrix(part, "whole-none", part["outcome"] == "correct")

    def silent(df: pd.DataFrame):
        return matrix(df, "none", df["outcome"] == "silent")

    pairs = {name: (measure(second), measure(first)) for name, measure in {
        f"Correct with complete data and no signal, {MISLED}": one_model,
        "Effect of self-review on correct answers with complete data, pooled": _review_effect,
        "Silent failures with the page limit and no signal, pooled": silent}.items()}
    adjusted = holm({k: sign_flip_p(a, b) for k, (a, b) in pairs.items()})
    rows = []
    for name, (a, b) in pairs.items():
        e = paired_difference(a, b)
        rows.append({"comparison": name, "first": float(b.mean()), "second": float(a.mean()),
                     "difference": e.point, "low": e.low, "high": e.high,
                     "p_holm": adjusted[name]})
    return pd.DataFrame(rows)


def _clear_steps(df: pd.DataFrame) -> Prediction:
    table = contrasts(df).set_index(["outcome", "contrast"])
    found, held = [], True
    for outcome, name in CLEAR_STEPS:
        r = table.loc[(outcome, name)]
        held &= bool(r["high"] < 0 if outcome == "silent" else r["low"] > 0)
        found.append(f"{name} {100 * r['difference']:+.0f} "
                     f"[{100 * r['low']:+.0f}, {100 * r['high']:+.0f}]")
    return Prediction("4. The four clear steps of the first study repeat", "; ".join(found), held)


def predictions(df: pd.DataFrame) -> list[Prediction]:
    """Score the five predictions on the study without a preview."""
    def count(arm: str, outcome: str, model: str) -> int:
        part = df[(df["arm"] == arm) & (df["model"] == model)]
        return int((part["outcome"] == outcome).sum())

    control = count("whole-none", "correct", MISLED)
    harm = -float(_review_effect(df).mean())
    silent = float((df.loc[df["arm"] == "none", "outcome"] == "silent").mean())
    compared = df[df["kind"] == "count_difference"]
    gate = compared[(compared["arm"] == "gate") & (compared["model"] == LARGE)]
    missed = int((gate["outcome"] == "silent").sum())
    return [
        Prediction(f"1. {MISLED} answers at least {MIN_CONTROL_CORRECT} of 40 correctly with "
                   "complete data and no signal", f"{control} of 40",
                   control >= MIN_CONTROL_CORRECT),
        Prediction("2. Self-review lowers correct answers on complete data by less than 10 points",
                   f"{100 * harm:.1f} points lower", harm < MAX_REVIEW_HARM - 1e-9),
        Prediction("3. At least 80% of answers are silent failures with the limit and no signal",
                   f"{100 * silent:.1f}%", silent >= MIN_SILENT_WITHOUT_SIGNAL - 1e-9),
        _clear_steps(df),
        Prediction(f"5. {LARGE} still fails silently under gate when comparing two excavators",
                   f"{missed} of {len(gate)}", missed >= 1),
    ]


def agreement(first: pd.DataFrame, repeat: pd.DataFrame) -> tuple[int, int]:
    """(episodes with the same outcome as before, episodes repeated)."""
    keys = ["model", "arm", "task_id"]
    both = repeat.merge(first, on=keys, suffixes=("", "_first"))
    if len(both) != len(repeat):
        raise ValueError("a repeated episode is not in the first study")
    return int((both["outcome"] == both["outcome_first"]).sum()), len(both)


def _between_table(first: pd.DataFrame, second: pd.DataFrame) -> list[str]:
    lines = ["## With and without the preview (percentage points)", "",
             "| Comparison | With | Without | Change | Holm p |", "| --- | --- | --- | --- | --- |"]
    for r in between(first, second).itertuples():
        lines.append(f"| {r.comparison} | {100 * r.first:+.0f} | {100 * r.second:+.0f} | "
                     f"{100 * r.difference:+.0f} [{100 * r.low:+.0f}, {100 * r.high:+.0f}] | "
                     f"{r.p_holm:.4f} |")
    return lines


def report(first: pd.DataFrame, second: pd.DataFrame, repeat: pd.DataFrame) -> str:
    same, total = agreement(first, repeat)
    verdict = [f"| {p.text} | {p.found} | {'Held' if p.held else 'Did not hold'} |"
               for p in predictions(second)]
    return join_tables(
        ["# The repeat without a preview"],
        ["## Repeat check", "", f"{same} of {total} repeated episodes had the same outcome as in "
         f"the first study. The protocol asked for at least {MIN_REPEATED} of 72."],
        ["## Predictions", "", "| Prediction | Found | Result |", "| --- | --- | --- |", *verdict],
        _between_table(first, second), outcome_table(pooled(second)),
        contrast_table(contrasts(second)), model_table(rates(second)),
        behaviour_table(behaviour(second)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "results")
    root = parser.parse_args().results
    folders = {name: root / s.folder for name, s in STUDIES.items()}
    first, second, repeat = (read_episodes(folders[n]) for n in ("preview", "no-preview", "repeat"))
    check_complete(first)
    check_complete(second)
    expected = len(json.loads((folders["repeat"] / "tasks.json").read_text()))
    cells = expected * len(STUDIES["repeat"].arms) * first["model"].nunique()
    if len(repeat) != cells:
        raise ValueError(f"repeat check has {len(repeat)} of {cells} episodes")
    text = report(first, second, repeat)
    (folders["no-preview"] / "comparison.md").write_text(text)
    draw_outcomes(rates(second), ROOT / "docs" / "outcomes-no-preview.png")
    draw_comparison(rates(first), rates(second), ROOT / "docs" / "preview-comparison.png")
    print(text)


if __name__ == "__main__":
    main()
