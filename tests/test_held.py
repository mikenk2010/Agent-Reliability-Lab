"""The signals that remember every page held so far, and the refusals that go with them."""
import json

import pytest

from partialdata.contract import Page, Signal, held_advice, held_envelope
from partialdata.tools import Toolbox


def page(offset, loaded, matched=107):
    return Page("q", offset, loaded, matched)


FIRST, SECOND, LAST = page(0, 50), page(50, 50), page(100, 7)


def search(box, **args):
    return box.call("search_work_orders", args)


def count(box, *ids):
    return box.call("aggregate", {"result_ids": list(ids), "operation": "count"})


def toolbox(orders, signal):
    return Toolbox(orders, signal, 50, has_preview=False, has_memory=True)


def test_counts_and_ids_cover_every_page_held():
    assert held_envelope({"r1": FIRST, "r3": SECOND}, Signal.FLAG) == {
        "rows_loaded": 100, "rows_matched": 107, "complete": False, "result_ids": ["r1", "r3"]}


def test_a_skipped_page_is_never_complete():
    # In the repeat study a page-only signal said `complete: true` here in 3 of 240 episodes.
    told = held_envelope({"r1": FIRST, "r2": LAST}, Signal.WARN)
    assert told["complete"] is False and told["rows_loaded"] == 57
    assert "offset=50" in told["warning"]


def test_a_repeated_page_is_neither_counted_nor_named():
    told = held_envelope({"r1": FIRST, "r2": FIRST, "r3": SECOND, "r4": LAST}, Signal.FLAG)
    assert (told["rows_loaded"], told["complete"]) == (107, True)
    assert told["result_ids"] == ["r1", "r3", "r4"]


def test_the_warning_turns_into_a_list_of_ids_to_combine():
    told = held_envelope({"r1": FIRST, "r3": SECOND, "r4": LAST}, Signal.WARN)
    assert "warning" not in told
    assert told["note"] == "All 107 matching rows are loaded. Pass r1, r3, r4 together."


def test_a_result_that_fits_on_one_page_gets_no_advice():
    told = held_envelope({"r1": page(0, 20, 20)}, Signal.WARN)
    assert told == {"rows_loaded": 20, "rows_matched": 20, "complete": True, "result_ids": ["r1"]}


def test_a_search_without_matches_still_names_its_result():
    told = held_envelope({"r1": page(0, 0, 0)}, Signal.WARN)
    assert told["complete"] is True and told["result_ids"] == ["r1"]


@pytest.mark.parametrize("signal", [Signal.NONE, Signal.DOCS, Signal.GATE])
def test_signals_that_show_nothing_still_show_nothing(signal):
    assert held_envelope({"r1": FIRST}, signal) == {}


@pytest.mark.parametrize(("combined", "shown"), [
    (Signal.BOTH, Signal.WARN), (Signal.FLAG_GATE, Signal.FLAG)])
def test_combined_signals_show_what_their_first_half_shows(combined, shown):
    assert held_envelope({"r1": FIRST}, combined) == held_envelope({"r1": FIRST}, shown)
    assert combined.refuses and not shown.refuses


def test_held_advice_is_silent_when_the_ids_passed_are_enough():
    held = {"r1": FIRST, "r2": SECOND, "r3": LAST, "r4": FIRST}
    assert held_advice(held, ["r3", "r2", "r4"]) is None


def test_refusal_names_the_pages_already_held_instead_of_asking_for_them_again(orders):
    # The loop seen in both studies: refused for r2 alone, the agent reloaded page 1 as r3,
    # passed r3 alone, was told to load page 2, and so on until its turns ran out.
    box = toolbox(orders, Signal.GATE)
    search(box, asset="B")
    search(box, asset="B", offset=50)
    refusal = count(box, "r2")["error"]
    assert "offset" not in refusal and "pass r1, r2 together" in refusal
    assert count(box, "r1", "r2")["value"] == 100


def test_refusal_asks_for_the_page_that_is_really_missing(orders):
    box = toolbox(orders, Signal.BOTH)
    search(box, asset="B")
    assert "offset=50" in count(box, "r1")["error"]
    assert "offset=50" in search(box, asset="B")["warning"]  # page 1 again is no progress


def test_memory_keeps_searches_apart(orders):
    box = toolbox(orders, Signal.BOTH)
    search(box, asset="B")
    other = search(box, asset="C")
    assert other["complete"] is True and other["result_ids"] == ["r2"]
    assert count(box, "r2")["value"] == 20
    assert "error" in count(box, "r1", "r2")


def test_flag_then_refuse_gives_no_advice_until_the_flag_is_ignored(orders):
    box = toolbox(orders, Signal.FLAG_GATE)
    assert "offset" not in json.dumps(search(box, asset="B"))
    assert "offset=50" in count(box, "r1")["error"]


def test_warning_and_refusal_say_the_same_about_missing_rows(orders):
    box = toolbox(orders, Signal.BOTH)
    assert search(box, asset="B")["warning"] == count(box, "r1")["error"]


def test_without_memory_the_combination_is_the_two_published_signals(orders):
    both, warn, gate = (Toolbox(orders, s, 50, has_preview=False)
                        for s in (Signal.BOTH, Signal.WARN, Signal.GATE))
    assert search(both, asset="B") == search(warn, asset="B")
    search(gate, asset="B")
    assert count(both, "r1") == count(gate, "r1") and "error" in count(both, "r1")


def test_nothing_is_refused_when_the_result_is_whole(orders):
    box = Toolbox(orders, Signal.BOTH, None, has_preview=False, has_memory=True)
    assert search(box, asset="B")["complete"] is True
    assert count(box, "r1")["value"] == 100
