"""Ollama chat client with an on-disk cache that keeps the original timings."""
from __future__ import annotations

import hashlib
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

OLLAMA_URL = "http://localhost:11434"
OPTIONS = {"temperature": 0, "seed": 20270101, "num_ctx": 8192, "num_predict": 1024}
TIMEOUT_S = 300


@dataclass(frozen=True)
class Reply:
    message: dict
    prompt_tokens: int
    output_tokens: int
    seconds: float  # model time when the call was first made, not cache-read time
    is_cached: bool
    is_unreadable: bool = False  # the server dropped a malformed tool call


def _post(path: str, body: dict) -> dict:
    request = urllib.request.Request(
        OLLAMA_URL + path, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:300]
        raise RuntimeError(f"Ollama returned {exc.code} for {path}: {detail}") from exc


def _recover_dropped(raw: dict) -> dict:
    """Keep the model's own words when Ollama drops a tool call it cannot parse.

    Ollama then returns an empty message and no error. The token log still has the text.
    """
    rest = {k: v for k, v in raw.items() if k != "logprobs"}
    message = raw["message"]
    if message.get("tool_calls") or (message.get("content") or "").strip():
        return rest
    text = "".join(t["token"] for t in raw.get("logprobs") or [])
    return {**rest, "message": {**message, "content": text}, "is_unreadable": True}


def model_digest(model: str) -> str:
    """Digest of the exact local weights, so a cache never mixes model versions."""
    with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=10) as response:
        models = json.load(response)["models"]
    for entry in models:
        if entry["name"] == model:
            return entry["digest"]
    raise RuntimeError(f"{model} is not installed; run: ollama pull {model}")


class Client:
    """One model. Identical requests are answered from the cache."""

    def __init__(self, model: str, cache_dir: Path, supports_thinking: bool) -> None:
        self.model = model
        self.digest = model_digest(model)
        self._cache = cache_dir
        self._cache.mkdir(parents=True, exist_ok=True)
        self._extra = {"think": False} if supports_thinking else {}

    def chat(self, messages: list[dict], tools: list[dict]) -> Reply:
        body = {"model": self.model, "messages": messages, "tools": tools,
                "stream": False, "options": OPTIONS, "keep_alive": "10m", "logprobs": True,
                **self._extra}
        blob = json.dumps({"digest": self.digest, **body}, sort_keys=True)
        path = self._cache / f"{hashlib.sha256(blob.encode()).hexdigest()[:32]}.json"
        is_cached = path.exists()
        if is_cached:
            raw = json.loads(path.read_text())
        else:
            raw = _recover_dropped(_post("/api/chat", body))
            path.write_text(json.dumps(raw))
        nanos = raw.get("prompt_eval_duration", 0) + raw.get("eval_duration", 0)
        return Reply(raw["message"], raw.get("prompt_eval_count", 0),
                     raw.get("eval_count", 0), nanos / 1e9, is_cached,
                     raw.get("is_unreadable", False))
