"""The committed tables must be exactly what the committed logs produce."""
import shutil
import sys

import pytest

from partialdata import analyse, exploratory
from partialdata.experiment import ROOT

PUBLISHED = ROOT / "results" / "main"


@pytest.mark.parametrize(("module", "name"), [
    (analyse, "tables.md"), (exploratory, "exploratory.md")])
def test_published_table_matches_the_logs(module, name, tmp_path, monkeypatch):
    for path in (*PUBLISHED.glob("*.jsonl"), PUBLISHED / "power.csv", PUBLISHED / "tasks.json"):
        shutil.copy(path, tmp_path)
    monkeypatch.setattr(sys, "argv", ["prog", "--results", str(tmp_path)])
    monkeypatch.setattr(analyse, "draw_outcomes", lambda *_: None)
    monkeypatch.setattr(analyse, "draw_energy", lambda *_: None)
    module.main()
    assert (tmp_path / name).read_text() == (PUBLISHED / name).read_text()
