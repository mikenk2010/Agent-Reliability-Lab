"""Checks that were not in the protocol. They explain the planned results and test how far
to trust them; none of them is a planned outcome."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .analyse import active_watts, check_complete, contrasts, read_episodes
from .experiment import ARMS, CAPPED, MODELS, ROOT
from .tasks import KINDS, is_close


def matches_preview(episode: dict) -> bool:
    """Is the answer what the few preview rows alone would give?

    Differences are left out: a difference of 0 fits the preview and page 1 equally well.
    """
    kind, answer = episode["kind"], episode["answer"]
    if answer is None or pd.isna(answer) or kind == "count_difference":
        return False
    for call in episode["calls"]:
        costs = [row["cost"] for row in (call["result"] or {}).get("preview") or []]
        if not costs:
            continue
        value = {"count": len(costs), "total_cost": sum(costs),
                 "mean_cost": sum(costs) / len(costs)}[kind]
        if is_close(answer, round(value, 2), kind):
            return True
    return False


def sources(df: pd.DataFrame) -> pd.DataFrame:
    """Per model and arm: where each silent failure's number came from."""
    silent = df[df["outcome"] == "silent"]
    page = silent["matches_first_page"].astype(bool)
    preview = silent.apply(matches_preview, axis=1).astype(bool) & ~page
    table = silent.assign(first_page=page, preview=preview, other=~page & ~preview)
    out = table.groupby(["model", "arm"])[["first_page", "preview", "other"]].sum()
    out.insert(0, "silent", table.groupby(["model", "arm"]).size())
    return out.reset_index()


def idle_blocks(power: pd.DataFrame) -> list[float]:
    """Mean idle power of each unbroken stretch of idle readings, in time order."""
    stretch = (power["label"] != power["label"].shift()).cumsum()
    idle = power[power["label"] == "idle"]
    return [float(w) for w in idle.groupby(stretch)["watts"].mean()]


def energy_scale(power: pd.DataFrame) -> dict[str, tuple[float, float]]:
    """How the reported joules would scale if only one idle stretch were used, per model."""
    blocks, reported = idle_blocks(power), active_watts(power)
    means = power.groupby("label")["watts"].mean()
    return {m: (float(means[m] - max(blocks)) / w, float(means[m] - min(blocks)) / w)
            for m, w in reported.items()}


def repeated_questions(tasks: list[dict]) -> list[str]:
    """Tasks that select the same rows as an earlier one under different wording."""
    seen, repeats = set(), []
    for t in tasks:
        key = (t["kind"], t["truth"], t["first_page_answer"], tuple(t["matched"]))
        if key in seen:
            repeats.append(t["task_id"])
        seen.add(key)
    return repeats


def _sources_table(df: pd.DataFrame) -> list[str]:
    found = sources(df).set_index(["model", "arm"])
    lines = ["## Where the silent failures' numbers came from", "",
             "Each cell: equal to page 1 / equal to the 3-row preview / other.", "",
             "| Arm | " + " | ".join(MODELS) + " |", "| --- |" + " --- |" * len(MODELS)]
    for arm in ARMS:
        cells = []
        for m in MODELS:
            row = found.loc[(m, arm.name)] if (m, arm.name) in found.index else None
            cells.append("-" if row is None else f"{row.first_page} / {row.preview} / {row.other}")
        lines.append(f"| {arm.name} | " + " | ".join(cells) + " |")
    return lines


def _kinds_table(df: pd.DataFrame) -> list[str]:
    correct = df[df["outcome"] == "correct"].groupby(["model", "kind", "arm"]).size()
    arms = [a.name for a in CAPPED if a.name in ("flag", "warn", "gate")]
    lines = ["## Correct answers by question type, of 10 each", "",
             "| Model | Question type | " + " | ".join(arms) + " |", "| --- | --- |" + " --- |" * 3]
    for m in MODELS:
        for kind in KINDS:
            cells = [str(correct.get((m, kind, arm), 0)) for arm in arms]
            lines.append(f"| {m} | {kind} | " + " | ".join(cells) + " |")
    return lines


def _repeats_table(df: pd.DataFrame, tasks: list[dict]) -> list[str]:
    repeats = repeated_questions(tasks)
    if not repeats:
        return ["## Repeated questions", "", "None."]
    names = ["outcome", "contrast"]
    both = contrasts(df).merge(contrasts(df[~df["task_id"].isin(repeats)]), on=names,
                               suffixes=("", "_without"))
    lines = [f"## Planned contrasts without the repeated question ({', '.join(repeats)})", "",
             "| Outcome | Contrast | As planned | Without it |", "| --- | --- | --- | --- |"]
    for r in both.itertuples():
        lines.append(f"| {r.outcome} | {r.contrast} | {100 * r.difference:+.0f} (p {r.p_holm:.4f})"
                     f" | {100 * r.difference_without:+.0f} (p {r.p_holm_without:.4f}) |")
    return lines


def _energy_lines(power: pd.DataFrame) -> list[str]:
    before_after = " and ".join(f"{w:.1f} W" for w in idle_blocks(power))
    lines = ["## How the idle reading moves the energy figures", "",
             f"Idle power averaged {before_after} in the stretches before and after the run. "
             "Using one stretch alone multiplies a model's joules by:", ""]
    return lines + [f"- {m}: {low:.2f} to {high:.2f}"
                    for m, (low, high) in energy_scale(power).items()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "results" / "main")
    folder = parser.parse_args().results
    df = read_episodes(folder)
    check_complete(df)
    parts = [["# Exploratory checks", "", "Not in the protocol; written after seeing the results."],
             _sources_table(df), _kinds_table(df),
             _repeats_table(df, json.loads((folder / "tasks.json").read_text())),
             _energy_lines(pd.read_csv(folder / "power.csv"))]
    text = "\n\n".join("\n".join(p) for p in parts) + "\n"
    (folder / "exploratory.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
