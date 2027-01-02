"""Score the study that combines warning and refusal, as fixed in docs/protocol-combined.md."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .agent import MAX_STEPS
from .analyse import OUTCOMES, check_complete, join_tables, matrix, read_episodes
from .compare import MIN_SILENT_WITHOUT_SIGNAL, Prediction
from .experiment import COMBINED, MODELS, ROOT, STUDIES
from .stats import holm, paired_difference, sign_flip_p

COMPARISON = "count_difference"
MIN_BEST_CORRECT, MAX_BEST_SILENT = 96, 6  # of 120
MAX_CONTROL_LOSS = 0.05
# name, arms that have the feature, the same arms without it
EFFECTS = (
    ("Refusal added to the warning", ("both", "both-held"), ("warn", "warn-held")),
    ("Warning added to refusal", ("both", "both-held"), ("gate", "gate-held")),
    ("Remembering every page held", ("warn-held", "gate-held", "both-held"),
     ("warn", "gate", "both")),
    ("Flag instead of warning before refusal", ("flag-gate-held",), ("both-held",)),
)


def within(df: pd.DataFrame, limit: int) -> pd.DataFrame:
    """The same episodes stopped after `limit` turns. The agent is never told the limit."""
    return df.assign(outcome=df["outcome"].where(df["steps"] <= limit, "unfinished"),
                     steps=df["steps"].clip(upper=limit))


def _mean_over(df: pd.DataFrame, arms: tuple[str, ...], values: pd.Series) -> np.ndarray:
    return np.mean([matrix(df, arm, values) for arm in arms], axis=0)


def effects(df: pd.DataFrame, measure: str) -> pd.DataFrame:
    """The four planned effects on the comparison questions, Holm-adjusted together.

    `measure` is an outcome, or "steps" for the number of turns.
    """
    part = df[df["kind"] == COMPARISON]
    values = part["steps"] if measure == "steps" else part["outcome"] == measure
    pairs = {name: (_mean_over(part, on, values), _mean_over(part, off, values))
             for name, on, off in EFFECTS}
    adjusted = holm({name: sign_flip_p(a, b) for name, (a, b) in pairs.items()})
    rows = []
    for name, (a, b) in pairs.items():
        e = paired_difference(a, b)
        rows.append({"effect": name, "without": float(b.mean()), "with": float(a.mean()),
                     "difference": e.point, "low": e.low, "high": e.high,
                     "p_holm": adjusted[name]})
    return pd.DataFrame(rows)


def _raises_correct(number: int, row: pd.Series) -> Prediction:
    return Prediction(f"{number}. {row['effect']}: more correct answers",
                      f"{100 * row['difference']:+.0f} points "
                      f"[{100 * row['low']:+.0f}, {100 * row['high']:+.0f}]", bool(row["low"] > 0))


def predictions(df: pd.DataFrame) -> list[Prediction]:
    """Score the seven predictions."""
    def share(arm: str, outcome: str) -> float:
        return float((df.loc[df["arm"] == arm, "outcome"] == outcome).mean())

    unsignalled = share("none", "silent")
    correct = effects(df, "correct")
    turns = effects(df, "steps").iloc[1]
    best = df[(df["arm"] == "both-held") & (df["kind"] == COMPARISON)]["outcome"]
    right, silent = int((best == "correct").sum()), int((best == "silent").sum())
    loss = share("whole-none", "correct") - share("whole-both-held", "correct")
    return [
        Prediction("1. With no signal, at least 80% of answers to the new questions are false claims",
                   f"{100 * unsignalled:.1f}%", unsignalled >= MIN_SILENT_WITHOUT_SIGNAL - 1e-9),
        *(_raises_correct(n, correct.iloc[n - 2]) for n in (2, 3, 4)),
        Prediction(f"5. both-held: at least {MIN_BEST_CORRECT} of 120 comparisons correct and at "
                   f"most {MAX_BEST_SILENT} false claims", f"{right} correct, {silent} false claims",
                   right >= MIN_BEST_CORRECT and silent <= MAX_BEST_SILENT),
        Prediction("6. Warning added to refusal: fewer turns",
                   f"{turns['difference']:+.1f} turns [{turns['low']:+.1f}, {turns['high']:+.1f}]",
                   bool(turns["high"] < 0)),
        Prediction("7. On complete data, both-held loses less than 5 points against no signal",
                   f"{100 * loss:.1f} points lower", loss < MAX_CONTROL_LOSS - 1e-9),
    ]


def _counts(outcomes: pd.Series) -> str:
    return " / ".join(str(int((outcomes == o).sum())) for o in OUTCOMES)


def _arm_table(df: pd.DataFrame) -> list[str]:
    is_comparison = df["kind"] == COMPARISON
    lines = ["## Outcomes by arm: correct / disclosed / false claim / unfinished", "",
             "| Arm | Comparisons | Single searches | Turns per comparison | Model seconds |",
             "| --- | --- | --- | --- | --- |"]
    for arm in COMBINED:
        mine = df["arm"] == arm.name
        two, one = df[mine & is_comparison], df[mine & ~is_comparison]
        lines.append(f"| {arm.name} | {_counts(two['outcome'])} | {_counts(one['outcome'])} | "
                     f"{two['steps'].mean():.1f} | {two['model_seconds'].mean():.1f} |")
    return lines


def _model_table(df: pd.DataFrame) -> list[str]:
    part = df[df["kind"] == COMPARISON]
    lines = ["## Comparisons by model: correct / false claim, of 40", "",
             "| Arm | " + " | ".join(MODELS) + " |", "| --- |" + " --- |" * len(MODELS)]
    for arm in COMBINED:
        cells = [part[(part["arm"] == arm.name) & (part["model"] == m)]["outcome"] for m in MODELS]
        lines.append(f"| {arm.name} | " + " | ".join(
            f"{(c == 'correct').sum()} / {(c == 'silent').sum()}" for c in cells) + " |")
    return lines


def _effect_table(df: pd.DataFrame, title: str) -> list[str]:
    lines = [f"## {title}", "",
             "| Effect | Measure | Without | With | Change [95% interval] | Holm p |",
             "| --- | --- | --- | --- | --- | --- |"]
    for measure, label, scale, digits in (("correct", "correct, %", 100, 0),
                                          ("silent", "false claims, %", 100, 0),
                                          ("steps", "turns", 1, 1)):
        for _, r in effects(df, measure).iterrows():
            off, on, change, low, high = (scale * r[k] for k in (
                "without", "with", "difference", "low", "high"))
            lines.append(f"| {r['effect']} | {label} | {off:.{digits}f} | {on:.{digits}f} | "
                         f"{change:+.{digits}f} [{low:+.{digits}f}, {high:+.{digits}f}] | "
                         f"{r['p_holm']:.4f} |")
    return lines


def report(df: pd.DataFrame) -> str:
    verdict = [f"| {p.text} | {p.found} | {'Held' if p.held else 'Did not hold'} |"
               for p in predictions(df)]
    return join_tables(
        ["# Warning and refusal together"],
        ["## Predictions", "", "| Prediction | Found | Result |", "| --- | --- | --- |", *verdict],
        _arm_table(df), _effect_table(df, "Planned effects on the comparison questions"),
        _model_table(df),
        _effect_table(within(df, MAX_STEPS),
                      f"The same effects if episodes stopped at the earlier limit of {MAX_STEPS}"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "results" / STUDIES["combined"].folder)
    folder = parser.parse_args().results
    df = read_episodes(folder)
    check_complete(df, COMBINED)
    text = report(df)
    (folder / "results.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
