"""Build a single-file HTML explorer of every episode, for reading runs by eye."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .experiment import ARMS, MODELS, ROOT

TEMPLATE = Path(__file__).with_name("explorer.html")
KEPT = ("model", "task_id", "arm", "outcome", "answer", "data_complete", "steps", "model_seconds")


def _slim_result(result: dict) -> dict:
    preview = result.get("preview")
    if not preview:
        return result
    return {**result, "preview": preview[:1], "preview_rows_hidden": len(preview) - 1}


def slim(episode: dict) -> dict:
    """What the explorer shows: the outcome and each call, with one preview row per search."""
    calls = [{**c, "result": _slim_result(c["result"])} for c in episode["calls"]]
    return {**{k: episode[k] for k in KEPT}, "calls": calls}


def render(episodes: list[dict], tasks: list[dict]) -> str:
    seen = {e["model"] for e in episodes}
    data = {"arms": [a.name for a in ARMS], "tasks": tasks,
            "models": [m for m in MODELS if m in seen] + sorted(seen - set(MODELS)),
            "has_preview": any("preview" in c["result"] for e in episodes for c in e["calls"]),
            "episodes": [slim(e) for e in episodes]}
    # "<\/" is the same JSON string but cannot end the surrounding script element.
    blob = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    return TEMPLATE.read_text().replace("__DATA__", blob)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "results" / "main")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "explorer.html")
    args = parser.parse_args()
    episodes = [json.loads(line) for path in sorted(args.results.glob("*.jsonl"))
                for line in path.read_text().splitlines()]
    if not episodes:
        raise SystemExit(f"No episodes in {args.results}")
    tasks = json.loads((args.results / "tasks.json").read_text())
    args.out.write_text(render(episodes, tasks))
    print(f"{len(episodes)} episodes -> {args.out}")


if __name__ == "__main__":
    main()
