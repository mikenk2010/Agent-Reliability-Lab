import pytest

from partialdata.data import RAW_NAME, Query, load, select
from partialdata.experiment import MAIN_SEED, PILOT_SEED, ROOT
from partialdata.tasks import KINDS, PAGE_LIMIT, generate, is_close

RAW = ROOT / "data" / "raw" / RAW_NAME
needs_data = pytest.mark.skipif(not RAW.exists(), reason="run `make data` first")


@pytest.mark.parametrize(("answer", "truth", "kind", "expected"), [
    (100, 100, "count", True), (99, 100, "count", False),
    (1000.9, 1000, "total_cost", True), (1002, 1000, "total_cost", False),
    (0.51, 0.50, "mean_cost", True), (3, 3, "count_difference", True),
])
def test_is_close(answer, truth, kind, expected):
    assert is_close(answer, truth, kind) is expected


def test_load_rejects_a_changed_file(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text("nope")
    with pytest.raises(ValueError, match="sha256"):
        load(path)


@needs_data
def test_dataset_matches_published_record_count():
    df = load(RAW)
    assert len(df) == 5485 and df["row_id"].is_unique and df["date"].is_monotonic_increasing


@needs_data
def test_every_task_is_affected_by_the_page_limit():
    tasks = generate(load(RAW), 10, MAIN_SEED)
    assert len(tasks) == 40 and {t.kind for t in tasks} == set(KINDS)
    assert len({t.question for t in tasks}) == 40
    for t in tasks:
        assert max(t.matched) > PAGE_LIMIT
        assert not is_close(t.first_page_answer, t.truth, t.kind)


@needs_data
def test_generation_is_deterministic_and_pilot_is_disjoint():
    df = load(RAW)
    main = generate(df, 10, MAIN_SEED)
    assert main == generate(df, 10, MAIN_SEED)
    asked = frozenset(t.question for t in main)
    pilot = generate(df, 1, PILOT_SEED, "p", asked)
    assert not asked & {t.question for t in pilot}


@needs_data
def test_truth_agrees_with_an_independent_sql_count():
    import sqlite3
    df = load(RAW)
    con = sqlite3.connect(":memory:")
    df.assign(date=df["date"].dt.strftime("%Y-%m-%d")).to_sql("wo", con, index=False)
    q = Query("D", "LEAK", "2006-01-01", "2008-12-31")
    n, cost = con.execute(
        "select count(*), sum(cost) from wo where asset='D' and instr(upper(description),'LEAK')"
        " and date between '2006-01-01' and '2008-12-31'").fetchone()
    rows = select(df, q)
    assert len(rows) == n and rows["cost"].sum() == pytest.approx(cost)
