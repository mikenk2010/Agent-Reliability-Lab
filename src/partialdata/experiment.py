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

from .agent import Chat, Episode, Prompting, run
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


@dataclass(frozen=True)
class Arm:
    name: str
    signal: Signal
    prompting: Prompting = Prompting.PLAIN
    is_capped: bool = True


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


_SECOND_PROTOCOL = "docs/protocol-no-preview.md"
STUDIES = {
    "preview": Study("main", "pilot", "docs/protocol.md", has_preview=True),
    "no-preview": Study("no-preview", "no-preview-pilot", _SECOND_PROTOCOL, has_preview=False),
    # Two arms of the first study again, with saved replies ignored: do the models still agree?
    "repeat": Study("repeat", "repeat-pilot", _SECOND_PROTOCOL, has_preview=True,
                    arms=CONTROL_PAIR, per_kind=3, cache="cache-repeat"),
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


def run_one(task: Task, arm: Arm, client: Chat, df: pd.DataFrame,
            has_preview: bool = True) -> dict:
    toolbox = Toolbox(df, arm.signal, PAGE_LIMIT if arm.is_capped else None, has_preview)
    tools = schemas(arm.signal, arm.is_capped, has_preview)
    ep = run(task.question, client, toolbox, tools, arm.prompting)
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
                row = run_one(task, arm, client, df, study.has_preview)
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
    main_tasks = generate(df, TASKS_PER_KIND, MAIN_SEED)
    tasks, out = pick_tasks(main_tasks, study), ROOT / "results" / study.folder
    if args.pilot:
        main_questions = frozenset(t.question for t in main_tasks)
        tasks = generate(df, 1, PILOT_SEED, prefix="p", exclude=main_questions)
        out = ROOT / "results" / study.pilot_folder
    out.mkdir(parents=True, exist_ok=True)
    (out / "tasks.json").write_text(json.dumps([t.to_dict() for t in tasks], indent=1))
    for model in args.models:
        run_model(model, tasks, study, df, out)


if __name__ == "__main__":
    main()
