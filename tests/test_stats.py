import numpy as np
import pytest

from partialdata.stats import holm, paired_difference, ratio, sign_flip_p, wilson


def test_wilson_matches_a_published_value():
    # Newcombe (1998), Statistics in Medicine 17:857-872, Table I: 81/263, score method
    e = wilson(81, 263)
    assert (round(e.low, 4), round(e.high, 4)) == (0.2553, 0.3662)


def test_wilson_has_width_at_the_extremes():
    assert wilson(0, 40).low == 0 and 0.05 < wilson(0, 40).high < 0.12
    assert wilson(40, 40).high == pytest.approx(1) and wilson(40, 40).low < 0.95


def test_wilson_rejects_impossible_counts():
    with pytest.raises(ValueError):
        wilson(5, 4)


def test_paired_difference_uses_tasks_as_rows():
    a, b = np.ones((40, 3)), np.zeros((40, 3))
    e = paired_difference(a, b)
    assert (e.point, e.low, e.high) == (1, 1, 1)


def test_clustered_interval_is_wider_when_models_agree():
    rng = np.random.default_rng(0)
    task = rng.integers(0, 2, 40).astype(float)
    agree = np.column_stack([task] * 3)
    mixed = rng.integers(0, 2, (40, 3)).astype(float)
    def width(x):
        e = paired_difference(x, np.zeros_like(x))
        return e.high - e.low
    assert width(agree) > width(mixed)


def test_sign_flip_detects_a_difference_and_not_its_absence():
    a = np.ones(40)
    assert sign_flip_p(a, np.zeros(40)) < 0.001
    assert sign_flip_p(a, a) == 1
    five = sign_flip_p(np.ones(5), np.zeros(5))
    assert five == pytest.approx(2 / 32, abs=0.01)  # exact two-sided value


def test_ratio_and_its_infinite_case():
    assert ratio(np.full(10, 6.0), np.full(10, 2.0)).point == 3
    assert ratio(np.ones(10), np.zeros(10)).point == np.inf


def test_holm_worked_example_and_monotonicity():
    out = holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert out == pytest.approx({"a": 0.03, "b": 0.06, "c": 0.06})


@pytest.mark.parametrize("fn", [paired_difference, sign_flip_p, ratio])
def test_mismatched_shapes_are_rejected(fn):
    with pytest.raises(ValueError):
        fn(np.ones(3), np.ones(4))
