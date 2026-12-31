import pytest

from partialdata.contract import Page, Signal, advice, envelope, missing_from


def page(offset, loaded, matched=120):
    return Page("q", offset, loaded, matched)


@pytest.mark.parametrize(("pages", "expected"), [
    ([page(0, 50)], 50),
    ([page(0, 50), page(50, 50)], 100),
    ([page(0, 50), page(100, 20)], 50),                 # hole in the middle
    ([page(50, 50), page(0, 50), page(100, 20)], None),  # any order
    ([page(0, 50), page(0, 50)], 50),                   # same page twice is not progress
    ([page(50, 50)], 0),                                # first page never loaded
    ([page(0, 0, 0)], None),                            # nothing matched: complete
])
def test_missing_from_finds_first_uncovered_row(pages, expected):
    assert missing_from(pages) == expected


def test_missing_from_rejects_empty_input():
    with pytest.raises(ValueError, match="at least one page"):
        missing_from([])


def test_page_rejects_negative_sizes():
    with pytest.raises(ValueError, match="non-negative"):
        page(-1, 50)


def test_advice_names_next_offset_and_is_silent_when_complete():
    assert "offset=50" in advice([page(0, 50)])
    assert advice([page(0, 120)]) is None


def test_advice_says_to_combine_pages():
    # Pilot: told only to "load the rest", a model alternated between pages 1 and 2 forever.
    assert "every page's result_id together" in advice([page(50, 50)])


def test_warning_and_refusal_share_one_sentence():
    first = page(0, 50)
    assert envelope(first, Signal.WARN)["warning"] == advice([first])


@pytest.mark.parametrize("signal", [Signal.NONE, Signal.DOCS, Signal.GATE])
def test_envelope_is_empty_when_result_carries_no_signal(signal):
    assert envelope(page(0, 50), signal) == {}


def test_envelope_levels_are_cumulative():
    counts = envelope(page(0, 50), Signal.COUNTS)
    flag = envelope(page(0, 50), Signal.FLAG)
    warn = envelope(page(0, 50), Signal.WARN)
    assert counts == {"rows_loaded": 50, "rows_matched": 120}
    assert flag == {**counts, "complete": False}
    assert set(warn) - set(flag) == {"warning"}


def test_warning_disappears_on_the_last_page():
    assert envelope(page(100, 20), Signal.WARN) == envelope(page(100, 20), Signal.FLAG)
    assert envelope(page(100, 20), Signal.FLAG)["complete"] is True
