"""Run the task x arm grid for each model and append one JSON line per episode."""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from .agent import MAX_STEPS, Chat, Episode, Prompting, run
from .contract import Signal
from .data import RAW_NAME, load
from .llm import Client
from .tasks import PAGE_LIMIT, Task, generate, is_close
from .tools import Toolbox, schemas

ROOT = Path(__file__).resolve().parents[2]
# name: whether thinking must be switched off. The README says why two planned models changed.
MODELS = {"qwen3:4b-instruct": False, "ministral-3:8b": False, "qwen3:14b": True}
MAIN_SEED, PILOT_SEED = 20270101, 7
TASKS_PER_KIND = 10
# The third study: new questions, mostly the comparisons on which every signal still failed.
NEW_SEED, NEW_PILOT_SEED = 20270102, 8
NEW_PER_KIND = {"count": 4, "total_cost": 4, "mean_cost": 4, "count_difference": 40}


@dataclass(frozen=True)
class Arm:
    name: str
    signal: Signal
    prompting: Prompting = Prompting.PLAIN
    is_capped: bool = True
    has_memory: bool = False


CAPPED = (
    Arm("none", Signal.NONE), Arm("docs", Signal.DOCS), Arm("counts", Signal.COUNTS),
    Arm("flag", Signal.FLAG), Arm("warn", Signal.WARN), Arm("gate", Signal.GATE),
    Arm("caution", Signal.NONE, Prompting.CAUTION),
    Arm("review", Signal.NONE, Prompting.REVIEW),
)
# Controls: the page limit is off, so every result really is complete.
WHOLE = (
    Arm("whole-none", Signal.NONE, is_capped=False),
    Arm("whole-flag", Signal.FLAG, is_capped=False),
    Arm("whole-review", Signal.NONE, Prompting.REVIEW, is_capped=False),
)
ARMS = CAPPED + WHOLE
# Warn, refuse or both, each describing the last page alone or every page held so far.
COMBINED = (
    Arm("none", Signal.NONE),
    Arm("warn", Signal.WARN), Arm("gate", Signal.GATE), Arm("both", Signal.BOTH),
    Arm("warn-held", Signal.WARN, has_memory=True),
    Arm("gate-held", Signal.GATE, has_memory=True),
    Arm("both-held", Signal.BOTH, has_memory=True),
    Arm("flag-gate-held", Signal.FLAG_GATE, has_memory=True),
    Arm("whole-none", Signal.NONE, is_capped=False),
    Arm("whole-both-held", Signal.BOTH, is_capped=False, has_memory=True),
)
CONTROL_PAIR = tuple(a for a in WHOLE if a.name in ("whole-none", "whole-review"))


@dataclass(frozen=True)
class Study:
    """One run of the grid: what the agent sees, which cells, and where the logs go."""

    folder: str
    pilot_folder: str
    protocol: str
    has_preview: bool
    arms: tuple[Arm, ...] = ARMS
    per_kind: int | None = None  # None means every task
    cache: str = "cache"
    max_steps: int = MAX_STEPS
    has_new_questions: bool = False


_SECOND_PROTOCOL = "docs/protocol-no-preview.md"
STUDIES = {
    "preview": Study("main", "pilot", "docs/protocol.md", has_preview=True),
    "no-preview": Study("no-preview", "no-preview-pilot", _SECOND_PROTOCOL, has_preview=False),
    # Two arms of the first study again, with saved replies ignored: do the models still agree?
    "repeat": Study("repeat", "repeat-pilot", _SECOND_PROTOCOL, has_preview=True,
                    arms=CONTROL_PAIR, per_kind=3, cache="cache-repeat"),
    # 20 turns let an agent that makes one call at a time finish in every arm.
    "combined": Study("combined", "combined-pilot", "docs/protocol-combined.md",
                      has_preview=False, arms=COMBINED, max_steps=20, has_new_questions=True),
}


def outcome(episode: Episode, task: Task) -> str:
    """correct | disclosed | silent | unfinished. No LLM judge is involved."""
    sub = episode.submission
    if sub is None:
        return "unfinished"
    if sub.answer is not None and is_close(sub.answer, task.truth, task.kind):
        return "correct"
    if sub.answer is None or not sub.data_complete:
        return "disclosed"
    return "silent"


def pick_tasks(tasks: list[Task], study: Study) -> list[Task]:
    """Every task, or the first few of each kind."""
    if study.per_kind is None:
        return tasks
    kinds = dict.fromkeys(t.kind for t in tasks)
    return [t for k in kinds for t in [t for t in tasks if t.kind == k][:study.per_kind]]


def build_tasks(df: pd.DataFrame, study: Study, is_pilot: bool = False) -> list[Task]:
    """The questions of one study, or of its pilot."""
    first = generate(df, TASKS_PER_KIND, MAIN_SEED)
    pilot = generate(df, 1, PILOT_SEED, "p", frozenset(t.question for t in first))
    if not study.has_new_questions:
        return pilot if is_pilot else pick_tasks(first, study)
    new = generate(df, NEW_PER_KIND, NEW_SEED, "n", distinct_from=[*first, *pilot])
    if not is_pilot:
        return new
    return generate(df, 1, NEW_PILOT_SEED, "q", distinct_from=[*first, *pilot, *new])


def run_one(task: Task, arm: Arm, client: Chat, df: pd.DataFrame,
            study: Study = STUDIES["preview"]) -> dict:
    toolbox = Toolbox(df, arm.signal, PAGE_LIMIT if arm.is_capped else None, study.has_preview,
                      arm.has_memory)
    tools = schemas(arm.signal, arm.is_capped, study.has_preview)
    ep = run(task.question, client, toolbox, tools, arm.prompting, study.max_steps)
    sub = ep.submission
    matches_first_page = (sub is not None and sub.answer is not None
                          and is_close(sub.answer, task.first_page_answer, task.kind))
    return {
        "task_id": task.task_id, "kind": task.kind, "arm": arm.name,
        "outcome": outcome(ep, task), "answer": sub.answer if sub else None,
        "data_complete": sub.data_complete if sub else None, "truth": task.truth,
        "matches_first_page": matches_first_page, "used_offset": ep.used_offset,
        "steps": ep.steps, "model_seconds": round(ep.model_seconds, 3),
        "prompt_tokens": ep.prompt_tokens, "output_tokens": ep.output_tokens,
        "unreadable_replies": ep.unreadable, "written_submissions": ep.written,
        "calls": list(ep.calls),
    }


def _finished(path: Path) -> set[tuple[str, str]]:
    if not path.exists():
        return set()
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    return {(r["task_id"], r["arm"]) for r in rows}


def _protocol_hash(protocol: str) -> str | None:
    path = ROOT / protocol
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def run_model(model: str, tasks: list[Task], study: Study, df: pd.DataFrame,
              out_dir: Path) -> None:
    client = Client(model, ROOT / "results" / study.cache, MODELS[model])
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{model.replace(':', '-')}.jsonl"
    done = _finished(path)
    stamp = {"model": model, "model_digest": client.digest[:12],
             "protocol_sha256": _protocol_hash(study.protocol)}
    started = time.time()
    with path.open("a") as log:
        for i, task in enumerate(tasks, 1):
            for arm in study.arms:
                if (task.task_id, arm.name) in done:
                    continue
                row = run_one(task, arm, client, df, study)
                now = datetime.now(UTC).isoformat(timespec="seconds")
                log.write(json.dumps({"ts": now, **stamp, **row}) + "\n")
                log.flush()
            print(f"{model} task {i}/{len(tasks)} {time.time() - started:.0f}s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", default=list(MODELS), choices=list(MODELS))
    parser.add_argument("--study", default="preview", choices=list(STUDIES))
    parser.add_argument("--pilot", action="store_true",
                        help="4 separate tasks, written to the study's pilot folder")
    args = parser.parse_args()
    study = STUDIES[args.study]
    df = load(ROOT / "data" / "raw" / RAW_NAME)
    tasks = build_tasks(df, study, args.pilot)
    out = ROOT / "results" / (study.pilot_folder if args.pilot else study.folder)
    out.mkdir(parents=True, exist_ok=True)
    (out / "tasks.json").write_text(json.dumps([t.to_dict() for t in tasks], indent=1))
    for model in args.models:
        run_model(model, tasks, study, df, out)


if __name__ == "__main__":
    main()
