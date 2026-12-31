import numpy as np
import pandas as pd
import pytest

from partialdata.analyse import (
    active_watts,
    behaviour,
    check_complete,
    contrasts,
    energy,
    pooled,
    rates,
    read_episodes,
    tables,
)
from partialdata.experiment import ARMS, MODELS
from partialdata.figures import draw_energy, draw_outcomes

WATTS = dict.fromkeys(MODELS, 10.0)


@pytest.fixture
def episodes():
    """Six tasks. `none` always fails silently, `warn` and `gate` are always correct."""
    def result(arm):
        if arm in ("warn", "gate") or arm.startswith("whole"):
            return "correct"
        return "disclosed" if arm in ("counts", "flag") else "silent"
    return pd.DataFrame([
        {"model": m, "arm": a.name, "task_id": f"t{i}", "outcome": result(a.name),
         "matches_first_page": True, "used_offset": a.name == "warn", "steps": 3,
         "model_seconds": 2.0}
        for m in MODELS for a in ARMS for i in range(6)])


def test_rates_and_pooled_agree(episodes):
    by_model, pool = rates(episodes), pooled(episodes)
    one = by_model.query("model == 'qwen3:14b' and arm == 'none' and outcome == 'silent'").iloc[0]
    assert (one.hits, one.n, one.rate) == (6, 6, 1.0)
    row = pool.query("arm == 'none' and outcome == 'silent'").iloc[0]
    assert row["rate"] == 1.0


def test_contrasts_have_the_right_sign(episodes):
    out = contrasts(episodes).set_index(["outcome", "contrast"])["difference"]
    assert out["silent", "counts - none"] == -1
    assert out["correct", "counts - none"] == 0
    assert out["correct", "warn - flag"] == 1


def test_energy_counts_failed_episodes_against_correct_ones(episodes):
    half = episodes.copy()
    half.loc[(half["arm"] == "warn") & half["task_id"].isin(["t0", "t1", "t2"]), "outcome"] = "silent"
    row = energy(half, WATTS).query("arm == 'warn'").iloc[0]
    assert row["joules_per_episode"] == 20 and row["joules_per_correct"] == 40


def test_energy_requires_power_for_every_model(episodes):
    with pytest.raises(ValueError, match="every model"):
        energy(episodes, {"qwen3:14b": 10.0})


def test_active_watts_subtracts_idle():
    power = pd.DataFrame({"label": ["idle", "idle", "m"], "watts": [20.0, 22.0, 51.0]})
    assert active_watts(power) == {"m": 30.0}
    with pytest.raises(ValueError, match="idle"):
        active_watts(power[power["label"] == "m"])


def test_incomplete_grid_is_refused(episodes):
    check_complete(episodes)
    with pytest.raises(ValueError, match="incomplete grid"):
        check_complete(episodes.iloc[1:])


def test_missing_model_is_refused(episodes):
    with pytest.raises(ValueError, match="incomplete grid.*ministral-3:8b"):
        check_complete(episodes[episodes["model"] != "ministral-3:8b"])


def test_read_episodes_rejects_duplicates_and_empty(tmp_path, episodes):
    with pytest.raises(SystemExit):
        read_episodes(tmp_path)
    line = episodes.iloc[0].to_json() + "\n"
    (tmp_path / "a.jsonl").write_text(line * 2)
    with pytest.raises(ValueError, match="twice"):
        read_episodes(tmp_path)


def test_tables_and_figures_render(tmp_path, episodes):
    by_model, joules = rates(episodes), energy(episodes, WATTS)
    text = tables(pooled(episodes), contrasts(episodes), by_model, joules, behaviour(episodes))
    assert "| none | 0% [0, 0]" in text and "none correct" in text and "nan" not in text
    draw_outcomes(by_model, tmp_path / "o.png")
    draw_energy(joules, by_model, tmp_path / "e.png")
    assert (tmp_path / "o.png").stat().st_size > 10_000
    assert np.isfinite(joules.query("arm == 'gate'")["joules_per_correct"]).all()
