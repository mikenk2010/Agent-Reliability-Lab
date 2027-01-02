import hashlib
import json

import pytest

from partialdata import experiment
from partialdata.contract import Signal
from partialdata.experiment import ARMS, ROOT, STUDIES, pick_tasks
from partialdata.tasks import Task
from partialdata.tools import Toolbox, schemas


def digest(tools):
    return hashlib.sha256(json.dumps(tools).encode()).hexdigest()[:16]


def test_tools_of_the_first_study_are_unchanged():
    seen = {digest(schemas(a.signal, a.is_capped)) for a in ARMS}
    assert seen == {"1bd33bcd2f522e1e", "b20048c844e07597"}


@pytest.mark.parametrize("signal", list(Signal))
def test_without_a_preview_nothing_mentions_one(orders, signal):
    box = Toolbox(orders, signal, 50, has_preview=False)
    result = box.call("search_work_orders", {"asset": "B"})
    assert "preview" not in result and result["result_id"] == "r1"
    assert "preview" not in json.dumps(schemas(signal, True, has_preview=False))


def test_removing_the_preview_changes_nothing_else(orders):
    shown = Toolbox(orders, Signal.WARN, 50).call("search_work_orders", {"asset": "B"})
    hidden = Toolbox(orders, Signal.WARN, 50, has_preview=False).call(
        "search_work_orders", {"asset": "B"})
    assert {k: v for k, v in shown.items() if k != "preview"} == hidden
    with_doc, without = schemas(Signal.DOCS, True), schemas(Signal.DOCS, True, has_preview=False)
    assert with_doc[1:] == without[1:]
    assert with_doc[0]["function"]["parameters"] == without[0]["function"]["parameters"]


def test_each_study_has_its_own_folder_and_a_protocol_on_disk():
    folders = [s.folder for s in STUDIES.values()]
    assert len(set(folders)) == len(folders)
    assert all((ROOT / s.protocol).exists() for s in STUDIES.values())


def test_repeat_check_bypasses_the_saved_replies_and_covers_every_kind():
    repeat = STUDIES["repeat"]
    assert repeat.has_preview and repeat.cache != STUDIES["preview"].cache
    tasks = [Task(f"t{i}", k, "q", 1.0, 2.0, (60,))
             for i, k in enumerate(k for k in ("a", "b", "c", "d") for _ in range(10))]
    chosen = pick_tasks(tasks, repeat)
    assert len(chosen) == 12 and {t.kind for t in chosen} == {"a", "b", "c", "d"}
    assert pick_tasks(tasks, STUDIES["no-preview"]) == tasks


def test_episode_is_run_without_a_preview(orders, monkeypatch):
    seen = {}

    def fake_run(question, client, toolbox, tools, prompting, max_steps):
        seen.update(box=toolbox, tools=tools)
        return experiment.Episode(None, 1, 0.0, 0, 0, (), 0, 0)
    monkeypatch.setattr(experiment, "run", fake_run)
    task = Task("t0", "count", "q", 100.0, 50.0, (100,))
    experiment.run_one(task, ARMS[0], None, orders, STUDIES["no-preview"])
    assert seen["box"].has_preview is False and "preview" not in json.dumps(seen["tools"])
