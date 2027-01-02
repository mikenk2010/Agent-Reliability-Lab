"""The third study's grid: new questions, ten arms, and room to finish in every one of them."""
import json
import re

import pytest

from partialdata.agent import MAX_STEPS
from partialdata.contract import Signal
from partialdata.data import RAW_NAME, load
from partialdata.experiment import COMBINED, ROOT, STUDIES, build_tasks, run_one
from partialdata.llm import Reply
from partialdata.tasks import PAGE_LIMIT, generate, is_close

RAW = ROOT / "data" / "raw" / RAW_NAME
needs_data = pytest.mark.skipif(not RAW.exists(), reason="run `make data` first")
STUDY = STUDIES["combined"]
SEARCH = re.compile(r"for excavator ([B-E])(?: with '(\w+)' in the description)?"
                    r"(?:, dated from (\S+) to (\S+) inclusive)?")


class Literal:
    """A stand-in model: one call per turn, doing exactly what the last tool result says.

    It never looks ahead, so it takes at least as many turns as a model that follows the advice.
    """

    def __init__(self, question, kind):
        letter, keyword, start, end = SEARCH.search(question).groups()
        self.operation = {"total_cost": "sum_cost", "mean_cost": "mean_cost"}.get(kind, "count")
        letters = [letter, *re.findall(r"there are for excavator ([B-E])", question)]
        base = {"keyword": keyword, "date_from": start, "date_to": end}
        self.todo = [{"asset": x, **base} for x in letters]
        self.ids, self.values, self.last = [], [], None

    def _next(self, result):
        if result is None:
            return "search_work_orders", self.todo[0]
        if "result_id" in result:
            self.ids.append(result["result_id"])
        advice = result.get("warning") or result.get("error") or ""
        offset = re.search(r"offset=(\d+)", advice)
        if offset:
            return "search_work_orders", {**self.todo[0], "offset": int(offset.group(1))}
        if "value" not in result:
            return "aggregate", {"result_ids": self.ids, "operation": self.operation}
        self.values.append(result["value"])
        self.todo, self.ids = self.todo[1:], []
        if self.todo:
            return "search_work_orders", self.todo[0]
        answer = self.values[0] - sum(self.values[1:])
        return "submit_answer", {"answer": answer, "data_complete": True}

    def chat(self, messages, tools):
        said = messages[-1]
        result = json.loads(said["content"]) if said["role"] == "tool" else None
        name, args = self._next(result)
        call = {"function": {"name": name, "arguments": args}}
        return Reply({"role": "assistant", "content": "", "tool_calls": [call]}, 1, 1, 0.1, False)


def arm(name):
    return next(a for a in COMBINED if a.name == name)


def test_every_combination_is_run_with_and_without_memory():
    grid = {(a.signal, a.has_memory) for a in COMBINED if a.is_capped}
    for signal in (Signal.WARN, Signal.GATE, Signal.BOTH):
        assert {(signal, False), (signal, True)} <= grid
    assert len({a.name for a in COMBINED}) == len(COMBINED) == 10


def test_earlier_studies_keep_their_turn_limit():
    assert {STUDIES[n].max_steps for n in ("preview", "no-preview", "repeat")} == {MAX_STEPS}
    assert STUDY.max_steps == 20 and STUDY.has_preview is False


def test_turn_limit_reaches_the_agent(orders):
    class Silent:
        def chat(self, messages, tools):
            return Reply({"role": "assistant", "content": "hm"}, 1, 1, 0.1, False)
    task = generate_one(orders)
    row = run_one(task, arm("both-held"), Silent(), orders, STUDY)
    assert (row["outcome"], row["steps"]) == ("unfinished", 20)


def generate_one(orders):
    from partialdata.tasks import Task
    return Task("n0", "count", "How many work orders are there for excavator B?", 100.0, 50.0, (100,))


@pytest.fixture(scope="module")
def table():
    if not RAW.exists():
        pytest.skip("run `make data` first")
    return load(RAW)


@pytest.fixture(scope="module")
def questions(table):
    return build_tasks(table, STUDY)


@needs_data
def test_published_questions_are_unchanged(table):
    made = [json.loads(json.dumps(t.to_dict())) for t in build_tasks(table, STUDIES["preview"])]
    for folder in ("main", "no-preview"):
        assert made == json.loads((ROOT / "results" / folder / "tasks.json").read_text())


@needs_data
def test_new_questions_are_the_ones_published_before_the_run(table, questions):
    published = json.loads((ROOT / "results" / STUDY.folder / "tasks.json").read_text())
    assert [json.loads(json.dumps(t.to_dict())) for t in questions] == published


@needs_data
def test_new_questions_share_no_search_with_each_other_or_with_earlier_ones(table, questions):
    new = questions
    old = build_tasks(table, STUDIES["preview"]) + build_tasks(table, STUDIES["preview"], True)
    pilot = build_tasks(table, STUDY, is_pilot=True)
    everything = [*old, *new, *pilot]
    assert len({t.question for t in everything}) == len(everything)
    sizes = [(t.kind, max(t.matched)) for t in [*new, *pilot]]
    assert len(set(sizes)) == len(sizes)
    assert not set(sizes) & {(t.kind, max(t.matched)) for t in old}
    assert sum(t.kind == "count_difference" for t in new) == 40 and len(new) == 52
    for t in new:
        assert max(t.matched) > PAGE_LIMIT
        assert not is_close(t.first_page_answer, t.truth, t.kind)


@needs_data
@pytest.mark.parametrize("name", [a.name for a in COMBINED if a.name not in ("none",)])
def test_doing_what_the_tool_says_gives_the_right_answer_within_the_limit(table, questions, name):
    rows = [run_one(t, arm(name), Literal(t.question, t.kind), table, STUDY)
            for t in questions]
    wrong = [(r["task_id"], r["outcome"], r["steps"]) for r in rows if r["outcome"] != "correct"]
    assert wrong == []
    assert max(r["steps"] for r in rows) <= STUDY.max_steps


@needs_data
def test_without_a_signal_the_same_follower_is_always_wrong(table, questions):
    rows = [run_one(t, arm("none"), Literal(t.question, t.kind), table, STUDY)
            for t in questions]
    assert {r["outcome"] for r in rows} == {"silent"}


def test_generate_without_distinct_rows_still_allows_repeats(table):
    assert len(generate(table, 10, 20270101)) == 40
