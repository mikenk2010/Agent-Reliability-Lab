"""Turn episode logs into every number, table and figure the README reports."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .experiment import ARMS, CAPPED, MODELS, ROOT, Arm
from .figures import draw_energy, draw_outcomes
from .stats import Estimate, holm, paired_difference, ratio, sign_flip_p, wilson

OUTCOMES = ("correct", "disclosed", "silent", "unfinished")
CONTRASTS = (("docs", "none"), ("counts", "none"), ("flag", "counts"), ("warn", "flag"),
             ("gate", "warn"), ("caution", "none"), ("review", "none"))


def read_episodes(folder: Path) -> pd.DataFrame:
    rows = [json.loads(line) for path in sorted(folder.glob("*.jsonl"))
            for line in path.read_text().splitlines()]
    if not rows:
        raise SystemExit(f"No episodes in {folder}")
    df = pd.DataFrame(rows)
    if df.duplicated(["model", "arm", "task_id"]).any():
        raise ValueError("the same episode was logged twice")
    return df


def check_complete(df: pd.DataFrame, arms: tuple[Arm, ...] = ARMS) -> None:
    """Refuse to analyse a grid with holes: a partial set must not look whole."""
    sizes = df.groupby(["model", "arm"])["task_id"].nunique().unstack(fill_value=0)
    expected = df["task_id"].nunique()
    absent = set(MODELS) - set(sizes.index)
    if absent:
        raise ValueError(f"incomplete grid, no episodes for {', '.join(sorted(absent))}")
    if set(sizes.columns) != {a.name for a in arms} or (sizes != expected).any(axis=None):
        raise ValueError(f"incomplete grid, expected {expected} tasks everywhere:\n{sizes}")


def matrix(df: pd.DataFrame, arm: str, values: pd.Series) -> np.ndarray:
    """Tasks in rows, models in columns, for one arm."""
    part = df.assign(value=values)[df["arm"] == arm]
    return part.pivot(index="task_id", columns="model", values="value").to_numpy(dtype=float)


def rates(df: pd.DataFrame) -> pd.DataFrame:
    """Per model and arm: share of each outcome, with Wilson 95% intervals."""
    rows = []
    for (model, arm), part in df.groupby(["model", "arm"]):
        for name in OUTCOMES:
            hits = int((part["outcome"] == name).sum())
            e = wilson(hits, len(part))
            rows.append({"model": model, "arm": arm, "outcome": name, "hits": hits,
                         "n": len(part), "rate": e.point, "low": e.low, "high": e.high})
    return pd.DataFrame(rows)


def pooled(df: pd.DataFrame) -> pd.DataFrame:
    """Per arm over all models, with task-bootstrap 95% intervals."""
    rows = []
    for arm in ARMS:
        for name in OUTCOMES:
            hit = matrix(df, arm.name, df["outcome"] == name)
            e = paired_difference(hit, np.zeros_like(hit))
            rows.append({"arm": arm.name, "outcome": name, "rate": e.point,
                         "low": e.low, "high": e.high})
    return pd.DataFrame(rows)


def contrasts(df: pd.DataFrame) -> pd.DataFrame:
    """The seven planned contrasts on each primary outcome, Holm-adjusted."""
    rows = []
    for name in ("silent", "correct"):
        hit = df["outcome"] == name
        pairs = {f"{a} - {b}": (matrix(df, a, hit), matrix(df, b, hit)) for a, b in CONTRASTS}
        adjusted = holm({k: sign_flip_p(a, b) for k, (a, b) in pairs.items()})
        for key, (a, b) in pairs.items():
            e = paired_difference(a, b)
            rows.append({"outcome": name, "contrast": key, "difference": e.point,
                         "low": e.low, "high": e.high, "p_holm": adjusted[key]})
    return pd.DataFrame(rows)


def active_watts(power: pd.DataFrame) -> dict[str, float]:
    """Mean power above idle for each model block."""
    means = power.groupby("label")["watts"].mean()
    if "idle" not in means:
        raise ValueError("power log has no idle block")
    return {m: float(means[m] - means["idle"]) for m in means.index if m != "idle"}


def energy(df: pd.DataFrame, watts: dict[str, float]) -> pd.DataFrame:
    """Joules above idle per episode and per correct answer, per model and arm."""
    joules = df["model_seconds"] * df["model"].map(watts)
    if joules.isna().any():
        raise ValueError("power log does not cover every model")
    rows = []
    for (model, arm), part in df.assign(joules=joules).groupby(["model", "arm"]):
        part = part.sort_values("task_id")
        ones = np.ones(len(part))
        each: Estimate = ratio(part["joules"].to_numpy(), ones)
        good: Estimate = ratio(part["joules"].to_numpy(),
                               (part["outcome"] == "correct").to_numpy())
        rows.append({"model": model, "arm": arm,
                     "joules_per_episode": each.point, "episode_low": each.low,
                     "episode_high": each.high, "joules_per_correct": good.point,
                     "correct_low": good.low, "correct_high": good.high})
    return pd.DataFrame(rows)


def behaviour(df: pd.DataFrame) -> pd.DataFrame:
    """How agents got there: paging, and whether wrong answers equal the first page."""
    capped = df[df["arm"].isin([a.name for a in CAPPED])]
    silent = capped[capped["outcome"] == "silent"]
    out = capped.groupby("arm").agg(asked_for_more=("used_offset", "mean"),
                                    mean_steps=("steps", "mean"))
    out["silent_equal_to_first_page"] = silent.groupby("arm")["matches_first_page"].mean()
    return out.reindex([a.name for a in CAPPED]).reset_index()


def _percent(p: float, low: float, high: float) -> str:
    return f"{100 * p:.0f}% [{100 * low:.0f}, {100 * high:.0f}]"


def outcome_table(pool: pd.DataFrame) -> list[str]:
    lines = ["## Outcomes pooled over models (95% task-bootstrap interval)", "",
             "| Arm | Correct | Disclosed | Silent | Unfinished |", "| --- | --- | --- | --- | --- |"]
    for arm in ARMS:
        cells = [_percent(*pool[(pool["arm"] == arm.name) & (pool["outcome"] == o)]
                          [["rate", "low", "high"]].iloc[0]) for o in OUTCOMES]
        lines.append(f"| {arm.name} | " + " | ".join(cells) + " |")
    return lines


def contrast_table(diff: pd.DataFrame) -> list[str]:
    lines = ["## Planned contrasts (percentage points)", "",
             "| Outcome | Contrast | Difference | Holm p |", "| --- | --- | --- | --- |"]
    for r in diff.itertuples():
        lines.append(f"| {r.outcome} | {r.contrast} | {100 * r.difference:+.0f} "
                     f"[{100 * r.low:+.0f}, {100 * r.high:+.0f}] | {r.p_holm:.4f} |")
    return lines


def model_table(by_model: pd.DataFrame) -> list[str]:
    lines = ["## By model: silent / correct, of 40 tasks", "",
             "| Arm | " + " | ".join(MODELS) + " |", "| --- |" + " --- |" * len(MODELS)]
    hits = by_model.set_index(["model", "arm", "outcome"])["hits"]
    for arm in ARMS:
        cells = [f"{hits[m, arm.name, 'silent']} / {hits[m, arm.name, 'correct']}"
                 for m in MODELS]
        lines.append(f"| {arm.name} | " + " | ".join(cells) + " |")
    return lines


def energy_table(joules: pd.DataFrame) -> list[str]:
    lines = ["## Energy above idle: joules per episode / per correct answer", "",
             "| Arm | " + " | ".join(MODELS) + " |", "| --- |" + " --- |" * len(MODELS)]
    j = joules.set_index(["model", "arm"])
    for arm in ARMS:
        cells = [f"{j.loc[(m, arm.name), 'joules_per_episode']:.0f} / "
                 f"{j.loc[(m, arm.name), 'joules_per_correct']:.0f}" for m in MODELS]
        lines.append(f"| {arm.name} | " + " | ".join(cells).replace("inf", "none correct") + " |")
    return lines


def behaviour_table(how: pd.DataFrame) -> list[str]:
    lines = ["## Behaviour on capped tasks, pooled", "",
             "| Arm | Asked for a later page | Mean model turns | Silent answers equal to page 1 |",
             "| --- | --- | --- | --- |"]
    for r in how.itertuples():
        same = "-" if pd.isna(r.silent_equal_to_first_page) else (
            f"{100 * r.silent_equal_to_first_page:.0f}%")
        lines.append(f"| {r.arm} | {100 * r.asked_for_more:.0f}% | {r.mean_steps:.1f} | {same} |")
    return lines


def join_tables(*parts: list[str]) -> str:
    return "\n\n".join("\n".join(p) for p in parts) + "\n"


def tables(pool: pd.DataFrame, diff: pd.DataFrame, by_model: pd.DataFrame,
           joules: pd.DataFrame, how: pd.DataFrame) -> str:
    """Markdown tables, in arm order."""
    return join_tables(outcome_table(pool), contrast_table(diff), model_table(by_model),
                       energy_table(joules), behaviour_table(how))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "results" / "main")
    folder = parser.parse_args().results
    df = read_episodes(folder)
    check_complete(df)
    watts = active_watts(pd.read_csv(folder / "power.csv"))
    by_model, pool, diff = rates(df), pooled(df), contrasts(df)
    joules, how = energy(df, watts), behaviour(df)
    for name, table in (("rates", by_model), ("pooled", pool), ("contrasts", diff),
                        ("energy", joules), ("behaviour", how)):
        table.round(4).to_csv(folder / f"{name}.csv", index=False)
    text = tables(pool, diff, by_model, joules, how)
    text += "\nMean power above idle: " + ", ".join(
        f"{m} {w:.1f} W" for m, w in watts.items()) + "\n"
    (folder / "tables.md").write_text(text)
    draw_outcomes(by_model, ROOT / "docs" / "outcomes.png")
    draw_energy(joules, by_model, ROOT / "docs" / "energy.png")
    print(text)


if __name__ == "__main__":
    main()
