"""The two README figures."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from .experiment import ARMS, CAPPED, MODELS  # noqa: E402

COLOURS = {"correct": "#257de0", "disclosed": "#f2a600", "silent": "#dc3c3d",
           "unfinished": "#b8b8b8"}
INK = {"correct": "white", "disclosed": "#191919", "silent": "white", "unfinished": "#191919"}
LEGEND = {"correct": "Correct", "disclosed": "Wrong or no answer, but said so",
          "silent": "Wrong, stated as complete", "unfinished": "Never answered"}
LABELS = {
    "none": "No signal", "docs": "Limit in tool description", "counts": "+ row counts",
    "flag": "+ complete: false", "warn": "+ what to do next", "gate": "Refuse to compute",
    "caution": "Cautious prompt", "review": "Self-review",
    "whole-none": "No limit", "whole-flag": "No limit, complete: true",
    "whole-review": "No limit, self-review",
}
MIN_CORRECT = 5  # below this, energy per correct answer is too unstable to plot
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "text.color": TEXT,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": TEXT,
                     "font.sans-serif": ["Helvetica Neue", "Arial", "DejaVu Sans"]})


def _clean(ax: plt.Axes) -> None:
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)


def draw_outcomes(rates: pd.DataFrame, path: Path) -> None:
    """Share of each outcome per arm, one panel per model."""
    arms = [a.name for a in CAPPED]
    # A gap separates changes to the tool result from changes to the prompt.
    y = [i + (0.6 if arm in ("caution", "review") else 0) for i, arm in enumerate(arms)]
    share = rates.set_index(["model", "arm", "outcome"])["rate"]
    fig, axes = plt.subplots(1, len(MODELS), figsize=(11, 4.6), sharey=True)
    for ax, model in zip(axes, MODELS, strict=True):
        for row, arm in zip(y, arms, strict=True):
            left = 0.0
            for name, colour in COLOURS.items():
                width = 100 * share[model, arm, name]
                if width == 0:
                    continue
                ax.barh(row, width, left=left, height=0.72, color=colour,
                        edgecolor="white", linewidth=2)
                if width >= 9:
                    ax.text(left + width / 2, row, f"{width:.0f}", ha="center", va="center",
                            color=INK[name], fontsize=9)
                left += width
        ax.set_title(model, loc="left", fontsize=11, fontweight="bold")
        ax.set_xlim(0, 100)
        ax.set_xticks([0, 50, 100], ["0", "50", "100%"])
        _clean(ax)
    axes[0].set_yticks(y, [LABELS[a] for a in arms])
    axes[0].invert_yaxis()
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in COLOURS.values()]
    fig.legend(handles, [LEGEND[k] for k in COLOURS], loc="lower center", ncol=4,
               frameon=False, handlelength=1, handleheight=1)
    fig.tight_layout(rect=(0, 0.07, 1, 1), w_pad=2)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def draw_energy(energy: pd.DataFrame, rates: pd.DataFrame, path: Path) -> None:
    """Joules per correct answer per arm, one panel per model, own scale per model."""
    arms = [a.name for a in CAPPED]
    table = energy.set_index(["model", "arm"])
    hits = rates[rates["outcome"] == "correct"].set_index(["model", "arm"])["hits"]
    fig, axes = plt.subplots(1, len(MODELS), figsize=(11, 4), sharey=True)
    for ax, model in zip(axes, MODELS, strict=True):
        finite = [table.loc[(model, a), "joules_per_correct"] for a in arms
                  if hits[model, a] >= MIN_CORRECT]
        limit = 1.35 * max(finite, default=1.0)
        for row, arm in enumerate(arms):
            n = hits[model, arm]
            if n < MIN_CORRECT:
                ax.text(0.01 * limit, row, f"only {n} of 40 correct", va="center",
                        color=MUTED, fontsize=9)
                continue
            value = table.loc[(model, arm), "joules_per_correct"]
            ax.barh(row, value, height=0.6, color=COLOURS["correct"])
            ax.text(value + 0.02 * limit, row, f"{value:,.0f}", va="center", fontsize=9)
        ax.set_title(model, loc="left", fontsize=11, fontweight="bold")
        ax.set_xlim(0, limit)
        ax.set_xlabel("Joules per correct answer")
        ax.xaxis.grid(True, color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        _clean(ax)
    axes[0].set_yticks(range(len(arms)), [LABELS[a] for a in arms])
    axes[0].set_ylim(len(arms) - 0.4, -0.6)  # rows without a bar still need their full height
    fig.tight_layout(w_pad=2)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def draw_comparison(first: pd.DataFrame, second: pd.DataFrame, path: Path) -> None:
    """Silent failures with and without the preview: two marks per arm, one panel per model."""
    arms = [a.name for a in ARMS]
    # Gaps separate changes to the result, changes to the prompt, and the controls.
    y = [i + (0.6 if i >= len(CAPPED) - 2 else 0) + (0.6 if i >= len(CAPPED) else 0)
         for i in range(len(arms))]
    before, after = (t[t["outcome"] == "silent"].set_index(["model", "arm"])["rate"] * 100
                     for t in (first, second))
    fig, axes = plt.subplots(1, len(MODELS), figsize=(11, 5), sharey=True)
    for ax, model in zip(axes, MODELS, strict=True):
        was, now = ([float(t[model, a]) for a in arms] for t in (before, after))
        ax.hlines(y, was, now, color="#b8b8b8", linewidth=2, zorder=1)
        ax.scatter(was, y, s=64, facecolor="white", edgecolor=COLOURS["silent"], linewidth=1.8,
                   zorder=2, label="With the 3-row preview", clip_on=False)
        ax.scatter(now, y, s=14, color=COLOURS["silent"], zorder=3, label="Without it",
                   clip_on=False)
        ax.set_title(model, loc="left", fontsize=11, fontweight="bold")
        ax.set_xlim(-2, 102)
        ax.set_xticks([0, 50, 100], ["0", "50", "100%"])
        ax.xaxis.grid(True, color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        _clean(ax)
    axes[0].set_yticks(y, [LABELS[a] for a in arms])
    axes[0].invert_yaxis()
    axes[1].set_xlabel("Wrong answers stated as complete")
    handles, names = axes[0].get_legend_handles_labels()
    fig.legend(handles, names, loc="lower center", ncol=2, frameon=False)
    fig.tight_layout(rect=(0, 0.06, 1, 1), w_pad=2)
    fig.savefig(path, dpi=200)
    plt.close(fig)
