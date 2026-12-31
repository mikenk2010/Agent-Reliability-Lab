import pandas as pd
import pytest

from partialdata.exploratory import (
    energy_scale,
    idle_blocks,
    matches_preview,
    repeated_questions,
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
