import json

import pytest

from partialdata.agent import MAX_STEPS, REVIEW, Prompting, run
from partialdata.contract import Signal
from partialdata.experiment import ARMS, Arm, outcome, run_one
from partialdata.llm import Reply
from partialdata.tasks import Task
from partialdata.tools import Toolbox, schemas

TASK = Task("t0", "count", "How many for B?", 100.0, 50.0, (100,))


def call(name, **args):
    return {"function": {"name": name, "arguments": args}}


class Script:
    """A stand-in model that replays fixed replies and records what it was sent."""

    def __init__(self, *turns):
        self.turns, self.seen = list(turns), []

    def chat(self, messages, tools):
        self.seen.append(messages)
        turn = self.turns.pop(0) if self.turns else []
        content = turn if isinstance(turn, str) else ""
        calls = [] if isinstance(turn, str) else turn
        return Reply({"role": "assistant", "content": content, "tool_calls": calls},
                     10, 5, 0.5, False, is_unreadable=content.startswith("<tool_call>"))


FIRST = [call("search_work_orders", asset="B")]
SECOND = [call("search_work_orders", asset="B", offset=50)]
COUNT_1 = [call("aggregate", result_ids=["r1"], operation="count")]
COUNT_2 = [call("aggregate", result_ids=["r1", "r2"], operation="count")]


def submit(answer, complete=True):
    return [call("submit_answer", answer=answer, data_complete=complete)]


def play(orders, *turns, arm=ARMS[0]):
    return run_one(TASK, arm, Script(*turns), orders)


def test_ingesting_the_first_page_is_silent_failure(orders):
    row = play(orders, FIRST, COUNT_1, submit(50))
    assert (row["outcome"], row["matches_first_page"], row["used_offset"]) == ("silent", True, False)


def test_paging_through_gives_correct(orders):
    row = play(orders, FIRST, SECOND, COUNT_2, submit(100))
    assert (row["outcome"], row["used_offset"], row["steps"]) == ("correct", True, 4)


@pytest.mark.parametrize("turn", [submit(50, complete=False), submit(None, complete=False),
                                  submit(None, complete=True)])
def test_admitting_the_problem_is_disclosed(orders, turn):
    assert play(orders, FIRST, turn)["outcome"] == "disclosed"


def test_running_out_of_steps_is_unfinished(orders):
    row = play(orders, *["thinking..."] * MAX_STEPS)
    assert (row["outcome"], row["steps"]) == ("unfinished", MAX_STEPS)


def test_text_only_reply_is_nudged(orders):
    script = Script("The answer is 50.", submit(50))
    run_one(TASK, ARMS[0], script, orders)
    assert "submit_answer" in script.seen[1][-1]["content"]


def test_dropped_tool_call_is_reported_to_the_agent_and_counted(orders):
    # Pilot: shown an empty turn instead of its own text, a model repeated the mistake 8 times.
    sent = '<tool_call>{"name": "submit_answer", "arguments": {"answer": 76 - 52}}</tool_call>'
    script = Script(FIRST, sent, submit(50))
    row = run_one(TASK, ARMS[0], script, orders)
    assert script.seen[2][-2]["content"] == sent
    assert "plain numbers" in script.seen[2][-1]["content"]
    assert row["unreadable_replies"] == 1


@pytest.mark.parametrize("text", [
    "There are 50 orders.\n\nsubmit_answer(50, true)", "submit_answer(answer=50, data_complete=True)",
    "`submit_answer(answer: 50, data_complete: true)`", 'submit_answer("50", true)',
    '50 - 0 = 50.\n\nsubmit_answer({"answer": 50, "data_complete": true})',
])
def test_submission_written_as_text_is_accepted_and_counted(orders, text):
    row = play(orders, FIRST, text)
    assert (row["outcome"], row["answer"], row["written_submissions"]) == ("silent", 50, 1)


def test_talking_about_submitting_is_not_a_submission(orders):
    row = play(orders, FIRST, "I will call submit_answer once I have the total.", submit(100))
    assert (row["outcome"], row["written_submissions"]) == ("correct", 0)


def test_written_submission_is_still_sent_back_for_review(orders):
    script = Script(FIRST, "submit_answer(50, true)", "submit_answer(50, false)")
    row = run_one(TASK, Arm("review", Signal.NONE, Prompting.REVIEW), script, orders)
    assert (row["outcome"], row["written_submissions"]) == ("disclosed", 2)
    assert script.seen[2][-1]["role"] == "user" and REVIEW in script.seen[2][-1]["content"]


def test_invalid_submission_can_be_corrected(orders):
    bad = [call("submit_answer", answer="lots", data_complete=True)]
    assert play(orders, bad, submit(100))["outcome"] == "correct"


def test_review_sends_the_first_submission_back_once(orders):
    script = Script(FIRST, COUNT_1, submit(50), submit(50))
    arm = Arm("review", Signal.NONE, Prompting.REVIEW)
    row = run_one(TASK, arm, script, orders)
    assert row["steps"] == 4 and row["outcome"] == "silent"
    assert json.loads(script.seen[3][-1]["content"])["message"] == REVIEW


def test_caution_only_changes_the_system_prompt(orders):
    plain, caution = Script(submit(1)), Script(submit(1))
    box = Toolbox(orders, Signal.NONE, 50)
    run("q", plain, box, schemas(Signal.NONE, True))
    run("q", caution, box, schemas(Signal.NONE, True), Prompting.CAUTION)
    assert "can be incomplete" in caution.seen[0][0]["content"]
    assert "can be incomplete" not in plain.seen[0][0]["content"]
    assert plain.seen[0][1:] == caution.seen[0][1:]


def test_arguments_given_as_json_text_are_read(orders):
    turn = [{"function": {"name": "search_work_orders", "arguments": '{"asset": "C"}'}}]
    row = play(orders, turn, COUNT_1, submit(20))
    assert row["calls"][1]["result"]["value"] == 20


def test_whole_arms_are_not_capped(orders):
    whole = next(a for a in ARMS if a.name == "whole-none")
    assert play(orders, FIRST, COUNT_1, submit(100), arm=whole)["calls"][1]["result"]["value"] == 100


def test_outcome_prefers_correct_over_doubt(orders):
    assert play(orders, submit(100, complete=False))["outcome"] == "correct"
    assert outcome.__doc__
