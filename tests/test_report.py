import json
import re

from partialdata.report import render, slim

EPISODE = {
    "ts": "2027-01-01T00:00:00+00:00", "model": "m", "model_digest": "d", "protocol_sha256": "p",
    "task_id": "t000", "kind": "count", "arm": "none", "outcome": "silent", "answer": 50,
    "data_complete": True, "truth": 93.0, "matches_first_page": True, "used_offset": False,
    "steps": 3, "model_seconds": 9.5, "prompt_tokens": 10, "output_tokens": 5,
    "calls": [
        {"name": "search_work_orders", "args": {"asset": "D"},
         "result": {"result_id": "r1", "preview": [{"cost": 1}, {"cost": 2}, {"cost": 3}]}},
        {"name": "aggregate", "args": {"result_ids": ["r1"]}, "result": {"value": 50}},
    ],
}
TASK = {"task_id": "t000", "kind": "count", "question": "How many </script><b>?", "truth": 93.0,
        "first_page_answer": 50.0, "matched": [93]}


def embedded(html):
    return json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>',
                                html, re.S).group(1))


def test_slim_keeps_calls_and_says_how_many_preview_rows_it_cut():
    out = slim(EPISODE)
    result = out["calls"][0]["result"]
    assert result["preview"] == [{"cost": 1}] and result["preview_rows_hidden"] == 2
    assert out["calls"][1]["result"] == {"value": 50}
    assert len(EPISODE["calls"][0]["result"]["preview"]) == 3, "input must not change"


def test_render_embeds_data_that_cannot_close_the_script_tag():
    data = embedded(render([EPISODE], [TASK]))
    assert data["tasks"][0]["question"] == TASK["question"]
    assert data["episodes"][0]["outcome"] == "silent"


def test_render_loads_nothing_from_the_network():
    html = render([EPISODE], [TASK])
    assert not re.search(r'(src|href)="https?://', html.replace('<a href="https://github.com', ""))
    assert "__DATA__" not in html


def test_render_says_whether_the_study_showed_a_preview():
    plain = {**EPISODE, "calls": EPISODE["calls"][1:]}
    assert embedded(render([EPISODE], [TASK]))["has_preview"] is True
    assert embedded(render([plain], [TASK]))["has_preview"] is False
