import pandas as pd
import pytest

from partialdata.exploratory import (
    energy_scale,
    idle_blocks,
    later_pages,
    matches_preview,
    repeated_questions,
    sent_back,
    sources,
)


def episode(kind="count", answer=3.0, costs=(10.0, 20.0, 30.0), **extra):
    preview = [{"cost": c} for c in costs]
    return {"model": "m", "arm": "none", "kind": kind, "answer": answer, "outcome": "silent",
            "matches_first_page": False,
            "calls": [{"name": "search_work_orders", "result": {"preview": preview}},
                      {"name": "aggregate", "result": {"value": 62}}], **extra}


@pytest.mark.parametrize(("kind", "answer", "expected"), [
    ("count", 3.0, True), ("count", 62.0, False),
    ("total_cost", 60.0, True), ("mean_cost", 20.0, True), ("mean_cost", 60.0, False),
    ("count_difference", 0.0, False),  # page 1 can also give 0, so the source is unknowable
    ("count", None, False),
])
def test_matches_preview(kind, answer, expected):
    assert matches_preview(episode(kind, answer)) is expected


def test_matches_preview_without_any_search():
    assert matches_preview({**episode(), "calls": []}) is False


def test_sources_split_false_claims_without_double_counting():
    df = pd.DataFrame([
        episode(), episode(matches_first_page=True), episode(answer=7.0),
        episode(outcome="correct")])
    row = sources(df).iloc[0]
    assert (row.silent, row.first_page, row.preview, row.other) == (3, 1, 1, 1)


def test_idle_blocks_are_split_by_the_model_runs():
    power = pd.DataFrame({"label": ["idle", "idle", "m", "idle"],
                          "watts": [20.0, 30.0, 40.0, 10.0]})
    assert idle_blocks(power) == [25.0, 10.0]


def test_energy_scale_shows_how_far_the_idle_choice_moves_the_joules():
    power = pd.DataFrame({"label": ["idle", "m", "idle"], "watts": [30.0, 50.0, 10.0]})
    assert energy_scale(power) == {"m": pytest.approx((20 / 30, 40 / 30))}


def test_repeated_questions_finds_different_wording_over_the_same_rows():
    same = {"kind": "count", "truth": 72.0, "first_page_answer": 50.0, "matched": [72]}
    tasks = [{"task_id": "a", **same}, {"task_id": "b", **same},
             {"task_id": "c", **same, "truth": 73.0, "matched": [73]}]
    assert repeated_questions(tasks) == ["b"]


def paged(*pages, outcome="silent"):
    """One search call per (asset, offset, loaded, matched)."""
    calls = [{"name": "search_work_orders", "args": {"asset": a, "offset": o},
              "result": {"result_id": "r", "rows_loaded": n, "rows_matched": m}}
             for a, o, n, m in pages]
    return {"model": "m", "arm": "warn", "outcome": outcome, "calls": calls}


@pytest.mark.parametrize(("pages", "expected"), [
    ([("D", 0, 50, 107)], "none"),
    ([("D", None, 50, 107), ("E", 0, 46, 46)], "none"),
    ([("D", 0, 50, 107), ("D", 50, 50, 107)], "some"),
    ([("D", 0, 50, 107), ("D", 50, 50, 107), ("D", 100, 7, 107)], "all"),
    ([("D", 0, 50, 107), ("D", 0, 50, 107), ("D", 50, 50, 107)], "some"),  # a repeat adds nothing
    ([("D", 0, 50, 64), ("D", 50, 14, 64), ("E", 0, 50, 62)], "some"),     # E is unfinished
    ([("D", "0", 50, 64), ("D", "50", 14, 64)], "all"),                    # models send text too
])
def test_later_pages(pages, expected):
    assert later_pages(paged(*pages)) == expected


def test_later_pages_ignores_failed_searches():
    episode = paged(("D", 0, 50, 64))
    episode["calls"].append({"name": "search_work_orders", "args": {"asset": "Z"},
                             "result": {"error": "no such asset"}})
    assert later_pages(episode) == "none"


def refusal(ids, offset):
    return {"name": "aggregate", "args": {"result_ids": ids, "operation": "count"},
            "result": {"error": f"Partial result: 50 of 107 matching rows are loaded. "
                                f"Load the rest with offset={offset}, then pass every page's "
                                f"result_id together."}}


def loaded(result_id, asset, offset):
    return {"name": "search_work_orders", "args": {"asset": asset, "offset": offset},
            "result": {"result_id": result_id}}


def test_sent_back_counts_only_refusals_for_a_page_already_held():
    calls = [loaded("r1", "D", 0), loaded("r2", "E", 0), refusal(["r1"], 50),
             loaded("r3", "D", 50), refusal(["r3"], 0),        # page 1 is r1
             refusal('["r1", "r3"]', 100), refusal(["r2"], 50)]  # D's page 2 is not E's
    assert sent_back({"calls": calls}) == (4, 1)


def test_sent_back_ignores_other_errors():
    other = {"name": "aggregate", "args": {"result_ids": ["r9"]},
             "result": {"error": "unknown result_id r9"}}
    assert sent_back({"calls": [other]}) == (0, 0)
