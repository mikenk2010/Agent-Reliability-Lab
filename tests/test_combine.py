import pandas as pd
import pytest

from partialdata.combine import EFFECTS, effects, predictions, report, within
from partialdata.experiment import COMBINED, MODELS

HELD = ("warn-held", "gate-held", "both-held")


def study(outcomes, turns=lambda m, a, i: 6):
    """52 questions as in the study: 12 single searches, then 40 comparisons."""
    kinds = ["count"] * 4 + ["total_cost"] * 4 + ["mean_cost"] * 4 + ["count_difference"] * 40
    return pd.DataFrame([
        {"model": m, "arm": a.name, "task_id": f"n{i:03d}", "kind": kind,
         "outcome": outcomes(m, a.name, i), "steps": turns(m, a.name, i), "model_seconds": 2.0}
        for m in MODELS for a in COMBINED for i, kind in enumerate(kinds)])


def expected(model, arm, i):
    """A study in which every prediction holds."""
    if arm == "none":
        return "silent"
    if arm.startswith("whole") or arm in ("both-held", "flag-gate-held") or i < 12:
        return "correct"
    good = {"warn": 2, "gate": 4, "both": 6, "warn-held": 4, "gate-held": 6}[arm]
    return "correct" if i % 10 < good else "silent" if arm.startswith("warn") else "disclosed"


def fewer_turns(model, arm, i):
    return 9 if arm.startswith("gate") else 6


def held(df):
    return [p.held for p in predictions(df)]


def test_all_predictions_can_hold():
    assert held(study(expected, fewer_turns)) == [True] * 7


@pytest.mark.parametrize(("number", "arms", "value", "share"), [
    (1, ("none",), "disclosed", 11),              # 78.8% silent
    (2, ("both", "both-held"), "silent", 52),     # adding refusal no longer helps the warning
    (3, ("gate", "gate-held"), "correct", 52),    # refusal alone is already perfect
    (4, HELD, "silent", 52),                      # remembering makes things worse
    (5, ("both-held",), "silent", 12 + 3),        # 9 silent of 120 is more than 6
    (7, ("whole-both-held",), "disclosed", 3),    # 5.8 points lost on complete data
])
def test_each_prediction_can_fail(number, arms, value, share):
    def changed(m, a, i):
        return value if a in arms and i < share else expected(m, a, i)
    assert held(study(changed, fewer_turns))[number - 1] is False


def test_turns_prediction_fails_when_the_warning_saves_none():
    assert held(study(expected))[5] is False


def test_effects_compare_only_the_named_arms_on_comparisons():
    out = effects(study(expected), "correct").set_index("effect")["difference"]
    assert list(out.index) == [name for name, _, _ in EFFECTS]
    assert out.iloc[0] == pytest.approx(0.5)     # (60 + 100) / 2 against (20 + 40) / 2
    assert out.iloc[1] == pytest.approx(0.3)     # against (40 + 60) / 2
    assert out.iloc[2] == pytest.approx(0.8 / 3)  # (40 + 60 + 100 - 20 - 40 - 60) / 3
    assert out.iloc[3] == 0


def test_identical_arms_have_no_effect():
    out = effects(study(lambda m, a, i: "correct"), "silent")
    assert (out["difference"] == 0).all() and (out["p_holm"] == 1).all()


def test_a_shorter_limit_turns_late_answers_into_unfinished_ones():
    df = study(expected, lambda m, a, i: 15 if a == "gate" else 14)
    short = within(df, 14)
    assert set(short.loc[short["arm"] == "gate", "outcome"]) == {"unfinished"}
    others = df["arm"] != "gate"
    assert (short.loc[others, "outcome"] == df.loc[others, "outcome"]).all()
    assert short["steps"].max() == 14
    assert "unfinished" not in set(df["outcome"]) and df["steps"].max() == 15


def test_report_shows_every_arm_and_verdict():
    text = report(study(expected, fewer_turns))
    assert text.count("| Held |") == 7 and "nan" not in text
    assert all(f"| {a.name} |" in text for a in COMBINED)
    assert "120 / 0 / 0 / 0" in text
