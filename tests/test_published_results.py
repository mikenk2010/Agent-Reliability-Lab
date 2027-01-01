"""The committed tables must be exactly what the committed logs produce."""
import shutil
import sys

import pytest

from partialdata import analyse, compare, exploratory
from partialdata.experiment import ROOT

RESULTS = ROOT / "results"


@pytest.mark.parametrize(("module", "folder", "name"), [
    (analyse, "main", "tables.md"), (exploratory, "main", "exploratory.md"),
    (exploratory, "no-preview", "exploratory.md")])
def test_published_table_matches_the_logs(module, folder, name, tmp_path, monkeypatch):
    published = RESULTS / folder
    for path in (*published.glob("*.jsonl"), *published.glob("*.csv"), published / "tasks.json"):
        shutil.copy(path, tmp_path)
    monkeypatch.setattr(sys, "argv", ["prog", "--results", str(tmp_path)])
    monkeypatch.setattr(analyse, "draw_outcomes", lambda *_: None)
    monkeypatch.setattr(analyse, "draw_energy", lambda *_: None)
    module.main()
    assert (tmp_path / name).read_text() == (published / name).read_text()


def test_published_comparison_matches_the_logs(tmp_path, monkeypatch):
    for folder in ("main", "no-preview", "repeat"):
        shutil.copytree(RESULTS / folder, tmp_path / folder)
    monkeypatch.setattr(sys, "argv", ["prog", "--results", str(tmp_path)])
    monkeypatch.setattr(compare, "draw_outcomes", lambda *_: None)
    monkeypatch.setattr(compare, "draw_comparison", lambda *_: None)
    (tmp_path / "no-preview" / "comparison.md").unlink()
    compare.main()
    name = "no-preview/comparison.md"
    assert (tmp_path / name).read_text() == (RESULTS / name).read_text()
