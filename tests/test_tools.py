import pytest

from partialdata.contract import Signal
from partialdata.tools import Submission, Toolbox, ToolError, parse_submission, schemas


def search(box, **args):
    return box.call("search_work_orders", args)


def total(box, ids, op="count"):
    return box.call("aggregate", {"result_ids": ids, "operation": op})


def test_capped_search_silently_loses_rows_without_a_signal(orders):
    box = Toolbox(orders, Signal.NONE, 50)
    first = search(box, asset="B")
    assert set(first) == {"result_id", "preview"}
    assert total(box, ["r1"])["value"] == 50  # truth is 100


def test_uncapped_search_returns_every_match(orders):
    box = Toolbox(orders, Signal.NONE, None)
    search(box, asset="B")
    assert total(box, ["r1"])["value"] == 100
    assert total(box, ["r1"], "sum_cost")["value"] == 5050


def test_pages_combine_and_repeated_pages_do_not_double_count(orders):
    box = Toolbox(orders, Signal.NONE, 50)
    search(box, asset="B")
    search(box, asset="B", offset=50)
    search(box, asset="B")
    assert total(box, ["r1", "r2", "r3"])["value"] == 100


def test_gate_refuses_partial_then_allows_complete(orders):
    box = Toolbox(orders, Signal.GATE, 50)
    assert "warning" not in search(box, asset="B")
    assert "offset=50" in total(box, ["r1"])["error"]
    search(box, asset="B", offset=50)
    assert total(box, ["r1", "r2"])["value"] == 100


def test_gate_checks_each_query_separately(orders):
    box = Toolbox(orders, Signal.GATE, 50)
    search(box, asset="C")
    search(box, asset="B")
    assert "error" in total(box, ["r1", "r2"])
    assert total(box, ["r1"])["value"] == 20


def test_filters_combine(orders):
    box = Toolbox(orders, Signal.NONE, None)
    search(box, asset="excavator b", keyword="leak", date_from="2005-01-02",
           date_to="2005-02-10")
    assert total(box, ["r1"])["value"] == 4


@pytest.mark.parametrize(("name", "args", "expected"), [
    ("search_work_orders", {"asset": "Z"}, "asset must be"),
    ("search_work_orders", {"date_from": "last year"}, "date_from must be"),
    ("search_work_orders", {"offset": "ten"}, "whole number"),
    ("search_work_orders", {"offset": -1}, "negative"),
    ("aggregate", {"result_ids": ["r9"], "operation": "count"}, "unknown result_id"),
    ("aggregate", {"result_ids": [], "operation": "count"}, "non-empty"),
    ("drop_table", {}, "unknown tool"),
])
def test_bad_calls_return_readable_errors(orders, name, args, expected):
    assert expected in Toolbox(orders, Signal.NONE, 50).call(name, args)["error"]


def test_unknown_operation_is_an_error(orders):
    box = Toolbox(orders, Signal.NONE, 50)
    search(box, asset="B")
    assert "operation must be" in total(box, ["r1"], "median")["error"]


@pytest.mark.parametrize("ids", ['["r1"]', "r1", "r1, r1", '"r1"'])
def test_result_ids_accept_common_model_formats(orders, ids):
    box = Toolbox(orders, Signal.NONE, None)
    search(box, asset="C")
    assert total(box, ids)["value"] == 20


def test_aggregate_over_no_rows(orders):
    box = Toolbox(orders, Signal.NONE, None)
    search(box, asset="E")
    assert total(box, ["r1"])["value"] == 0
    assert total(box, ["r1"], "mean_cost")["value"] is None


@pytest.mark.parametrize(("args", "expected"), [
    ({"answer": "1,234.50", "data_complete": "true"}, Submission(1234.5, True)),
    ({"answer": None, "data_complete": False}, Submission(None, False)),
    ({"answer": "null", "data_complete": False}, Submission(None, False)),
])
def test_parse_submission(args, expected):
    assert parse_submission(args) == expected


@pytest.mark.parametrize("args", [
    {"answer": "about 5", "data_complete": True}, {"answer": 5}, {"answer": 5, "data_complete": "x"},
])
def test_parse_submission_rejects_unusable_values(args):
    with pytest.raises(ToolError):
        parse_submission(args)


def test_only_docs_signal_changes_the_schema():
    plain = schemas(Signal.NONE, True)
    assert all(schemas(s, True) == plain for s in Signal if s is not Signal.DOCS)
    assert "at most 50 rows" in str(schemas(Signal.DOCS, True))
    assert schemas(Signal.DOCS, False) == plain
