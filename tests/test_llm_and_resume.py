import io
import json
import urllib.error

import pytest

from partialdata import experiment, llm
from partialdata.experiment import ARMS, Study, run_model
from partialdata.tasks import Task

RAW = {"message": {"role": "assistant", "content": "hi"}, "prompt_eval_count": 7,
       "eval_count": 3, "prompt_eval_duration": 1_000_000_000, "eval_duration": 500_000_000}


@pytest.fixture
def ollama(monkeypatch):
    """Replace the server. Returns the list of request bodies it received."""
    sent = []

    def post(path, body):
        sent.append(body)
        return RAW
    monkeypatch.setattr(llm, "_post", post)
    monkeypatch.setattr(llm, "model_digest", lambda model: f"digest-of-{model}")
    return sent


def test_repeat_request_is_served_from_cache_with_original_timing(ollama, tmp_path):
    client = llm.Client("m", tmp_path, supports_thinking=False)
    first, second = (client.chat([{"role": "user", "content": "q"}], []) for _ in range(2))
    assert len(ollama) == 1
    assert (first.is_cached, second.is_cached) == (False, True)
    assert first.seconds == second.seconds == 1.5
    assert (second.prompt_tokens, second.output_tokens) == (7, 3)


EMPTY = {**RAW, "message": {"role": "assistant", "content": ""}}


def test_text_of_a_dropped_call_is_recovered_with_a_second_request(tmp_path, monkeypatch):
    def post(_, body):
        tokens = [{"token": "<tool_call>"}, {"token": "{bad}"}]
        return {**EMPTY, "logprobs": tokens} if body.get("logprobs") else EMPTY
    monkeypatch.setattr(llm, "model_digest", lambda _: "d")
    monkeypatch.setattr(llm, "_post", post)
    client = llm.Client("m", tmp_path, supports_thinking=False)
    for reply in (client.chat([], []), client.chat([], [])):  # fresh, then cached
        assert reply.is_unreadable and reply.message["content"] == "<tool_call>{bad}"
        assert reply.seconds == 1.5, "the recovery request is not the model's work"


def test_dropped_call_stays_empty_when_the_engine_has_no_token_log(tmp_path, monkeypatch):
    def post(_, body):
        if body.get("logprobs"):
            raise RuntimeError("logprobs is not supported with tools")
        return EMPTY
    monkeypatch.setattr(llm, "model_digest", lambda _: "d")
    monkeypatch.setattr(llm, "_post", post)
    reply = llm.Client("m", tmp_path, supports_thinking=False).chat([], [])
    assert reply.is_unreadable and reply.message["content"] == ""


@pytest.mark.parametrize("message", [
    {"role": "assistant", "content": "hi"},
    {"role": "assistant", "content": "", "tool_calls": [{"function": {}}]},
])
def test_readable_replies_are_not_requested_twice(ollama, tmp_path, monkeypatch, message):
    monkeypatch.setitem(RAW, "message", message)
    reply = llm.Client("m", tmp_path, supports_thinking=False).chat([], [])
    assert not reply.is_unreadable and len(ollama) == 1 and "logprobs" not in ollama[0]


def test_different_message_tools_or_model_misses_the_cache(ollama, tmp_path):
    message = [{"role": "user", "content": "q"}]
    client = llm.Client("m", tmp_path, supports_thinking=False)
    client.chat(message, [])
    client.chat([{"role": "user", "content": "other"}], [])
    client.chat(message, [{"type": "function"}])
    llm.Client("m2", tmp_path, supports_thinking=False).chat(message, [])
    assert len(ollama) == 4


def test_thinking_is_switched_off_only_where_supported(ollama, tmp_path):
    llm.Client("a", tmp_path, supports_thinking=True).chat([], [])
    llm.Client("b", tmp_path, supports_thinking=False).chat([], [])
    assert ollama[0]["think"] is False and "think" not in ollama[1]


def test_missing_model_says_how_to_install_it(monkeypatch):
    monkeypatch.setattr(llm.urllib.request, "urlopen",
                        lambda *a, **k: io.BytesIO(b'{"models": []}'))
    with pytest.raises(RuntimeError, match="ollama pull nope"):
        llm.model_digest("nope")


def test_server_error_keeps_the_reason(monkeypatch):
    def fail(*_, **__):
        raise urllib.error.HTTPError("u", 500, "x", {}, io.BytesIO(b"out of memory"))
    monkeypatch.setattr(llm.urllib.request, "urlopen", fail)
    with pytest.raises(RuntimeError, match="500.*out of memory"):
        llm._post("/api/chat", {})


def test_lost_connection_is_retried_then_reported(monkeypatch):
    tries = []

    def drop(*_, **__):
        tries.append(1)
        if len(tries) < 3:
            raise TimeoutError("timed out")
        return io.BytesIO(b'{"ok": true}')
    monkeypatch.setattr(llm.urllib.request, "urlopen", drop)
    monkeypatch.setattr(llm.time, "sleep", lambda _: None)
    assert llm._post("/api/chat", {}) == {"ok": True}
    monkeypatch.setattr(llm.urllib.request, "urlopen",
                        lambda *_, **__: (_ for _ in ()).throw(urllib.error.URLError("refused")))
    with pytest.raises(RuntimeError, match="3 attempts.*refused"):
        llm._post("/api/chat", {})


def test_interrupted_run_resumes_without_repeating_episodes(ollama, tmp_path, monkeypatch, orders):
    monkeypatch.setattr(experiment, "ROOT", tmp_path)
    monkeypatch.setitem(experiment.MODELS, "m:1", False)
    tasks = [Task(f"t{i}", "count", f"q{i}", 100.0, 50.0, (100,)) for i in range(2)]
    study = Study("x", "y", "none.md", has_preview=True, arms=ARMS[:2])
    run_model("m:1", tasks[:1], study, orders, tmp_path)
    run_model("m:1", tasks, study, orders, tmp_path)
    rows = [json.loads(x) for x in (tmp_path / "m-1.jsonl").read_text().splitlines()]
    assert [(r["task_id"], r["arm"]) for r in rows] == [
        ("t0", "none"), ("t0", "docs"), ("t1", "none"), ("t1", "docs")]
    assert {r["model_digest"] for r in rows} == {"digest-of-m:"[:12]}
