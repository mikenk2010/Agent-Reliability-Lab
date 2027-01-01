import pandas as pd
import pytest

from partialdata.analyse import rates
from partialdata.compare import agreement, between, predictions, report
from partialdata.experiment import ARMS, MODELS
from partialdata.figures import draw_comparison

KINDS = ("count", "total_cost", "mean_cost", "count_difference")
MINISTRAL, LARGE = "ministral-3:8b", "qwen3:14b"


def study(outcomes):
    """40 tasks. `outcomes(model, arm, i)` gives each episode's outcome."""
    return pd.DataFrame([
        {"model": m, "arm": a.name, "task_id": f"t{i:02d}", "kind": KINDS[i // 10],
         "outcome": outcomes(m, a.name, i), "matches_first_page": True,
         "used_offset": False, "steps": 3, "answer": 1.0}
        for m in MODELS for a in ARMS for i in range(40)])


def expected(model, arm, i):
    """A study in which all five predictions hold."""
    if model == LARGE and arm == "gate" and i == 35:
        return "silent"
    if arm == "counts":
        return "disclosed" if i % 2 else "silent"
    if arm == "flag":
        return "disclosed"
    if arm == "warn":
        return "correct" if i % 2 else "disclosed"
    return "correct" if arm == "gate" or arm.startswith("whole") else "silent"


def with_preview(model, arm, i):
    """As above, but the preview misleads one model and self-review misleads all."""
    if arm == "whole-none" and model == MINISTRAL and i % 2:
        return "silent"
    if arm == "whole-review" and i % 4 == 0:
        return "silent"
    return expected(model, arm, i)


def held(second):
    return [p.held for p in predictions(second)]


def test_all_predictions_can_hold():
    assert held(study(expected)) == [True] * 5


@pytest.mark.parametrize(("number", "arm", "model", "value", "share"), [
    (1, "whole-none", MINISTRAL, "silent", 9),      # 31 of 40 is one short
    (2, "whole-review", None, "silent", 4),         # exactly 10 points is not less than 10
    (3, "none", None, "disclosed", 9),              # 77.5% silent
    (4, "gate", None, "disclosed", 40),             # refusal no longer beats a warning
    (5, "gate", LARGE, "correct", 40),              # no silent failure left
])
def test_each_prediction_can_fail_alone(number, arm, model, value, share):
    def changed(m, a, i):
        hit = a == arm and (model is None or m == model) and i < share
        return value if hit else expected(m, a, i)
    result = held(study(changed))
    assert result[number - 1] is False
    others = [h for n, h in enumerate(result, 1) if n != number and (number, n) != (4, 5)]
    assert all(others)


def test_between_measures_the_preview_and_nothing_else():
    first, second = study(with_preview), study(expected)
    out = between(first, second).set_index("comparison")["difference"]
    assert out.iloc[0] == 0.5                         # the misled model recovers half
    # Review effect was: whole-review 75% minus whole-none (100 + 50 + 100) / 3 = -8.3 points.
    assert out.iloc[1] == pytest.approx(1 / 12)
    assert out.iloc[2] == 0
    assert (between(first, first)["difference"] == 0).all()
    assert (between(first, first)["p_holm"] == 1).all()


def test_between_refuses_studies_with_different_questions():
    first = study(expected)
    other = first.assign(task_id=first["task_id"].replace({"t00": "t99"}))
    with pytest.raises(ValueError, match="same questions"):
        between(first, other)


def test_agreement_counts_only_the_repeated_episodes():
    first = study(expected)
    part = first[first["arm"].eq("whole-none") & first["task_id"].isin(["t00", "t01"])].copy()
    part.loc[part.index[0], "outcome"] = "silent"
    assert agreement(first, part) == (5, 6)
    with pytest.raises(ValueError, match="not in the first study"):
        agreement(first, part.assign(task_id="t77"))


def test_report_and_figure_render(tmp_path):
    first, second = study(with_preview), study(expected)
    text = report(first, second, first[first["arm"] == "whole-none"])
    assert "120 of 120" in text and "nan" not in text and text.count("| Held |") == 5
    draw_comparison(rates(first), rates(second), tmp_path / "c.png")
    assert (tmp_path / "c.png").stat().st_size > 10_000
