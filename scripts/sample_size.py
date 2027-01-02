"""How many comparison questions does the third study need?

Resamples the comparison questions of the first two studies, then supposes that each new feature
fixes a share of the failures and breaks 5% of the successes. Prints the chance that each of the
first three planned effects on correct answers is detected. Run: python scripts/sample_size.py
"""
from __future__ import annotations

import numpy as np

from partialdata.analyse import matrix, read_episodes
from partialdata.experiment import ROOT
from partialdata.stats import holm

RUNS, FLIPS, BREAKS, CHURN, FAMILY = 400, 1000, 0.05, 0.15, 4


def p_value(rng: np.random.Generator, per_question: np.ndarray) -> float:
    signs = rng.choice([-1.0, 1.0], (FLIPS, len(per_question)))
    null = np.abs((signs * per_question).mean(axis=1))
    return (int((null >= abs(per_question.mean()) - 1e-12).sum()) + 1) / (FLIPS + 1)


def flip(rng: np.random.Generator, correct: np.ndarray, fixes: float, breaks: float) -> np.ndarray:
    chance = rng.random(correct.shape)
    return np.where(correct == 1, chance >= breaks, chance < fixes).astype(float)


def one_run(rng: np.random.Generator, warn: np.ndarray, gate: np.ndarray, fixes_both: float,
            fixes_memory: float) -> tuple[list[float], list[bool]]:
    # New questions behave like the old ones, apart from some churn that keeps the average.
    warn, gate = (flip(rng, x, CHURN * x.mean(), CHURN * (1 - x.mean())) for x in (warn, gate))
    both = flip(rng, gate, fixes_both, BREAKS)
    held = [flip(rng, x, fixes_memory, BREAKS) for x in (warn, gate, both)]
    differences = {"refusal added": (both + held[2] - warn - held[0]) / 2,
                   "warning added": (both + held[2] - gate - held[1]) / 2,
                   "memory": (sum(held) - warn - gate - both) / 3}
    p = {k: p_value(rng, d.mean(axis=1)) for k, d in differences.items()}
    adjusted = holm({**p, "fourth": 1.0})  # the fourth planned effect is assumed absent
    assert len(adjusted) == FAMILY
    return [float(d.mean()) for d in differences.values()], [adjusted[k] < 0.05 for k in p]


def main() -> None:
    rng = np.random.default_rng(1)
    blocks = []
    for folder in ("main", "no-preview"):
        df = read_episodes(ROOT / "results" / folder)
        df = df[df["kind"] == "count_difference"]
        blocks.append([matrix(df, arm, df["outcome"] == "correct") for arm in ("warn", "gate")])
    warn, gate = (np.vstack(b) for b in zip(*blocks, strict=True))
    print("| Questions | Fixed by combining | Fixed by memory | Refusal added | Warning added | "
          "Memory |")
    print("| --- | --- | --- | --- | --- | --- |")
    for n in (24, 40):
        for fixes in ((0.3, 0.3), (0.5, 0.3), (0.5, 0.5)):
            rows = [rng.integers(0, len(warn), n) for _ in range(RUNS)]
            runs = [one_run(rng, warn[r], gate[r], *fixes) for r in rows]
            size = 100 * np.mean([r[0] for r in runs], axis=0)
            power = 100 * np.mean([r[1] for r in runs], axis=0)
            cells = " | ".join(f"{s:+.0f} points, {p:.0f}%" for s, p in zip(size, power, strict=True))
            print(f"| {n} | {fixes[0]:.0%} | {fixes[1]:.0%} | {cells} |")


if __name__ == "__main__":
    main()
