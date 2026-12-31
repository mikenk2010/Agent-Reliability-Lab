"""Ollama chat client with an on-disk cache that keeps the original timings."""
from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

OLLAMA_URL = "http://localhost:11434"
OPTIONS = {"temperature": 0, "seed": 20270101, "num_ctx": 8192, "num_predict": 1024}
TIMEOUT_S = 300
ATTEMPTS, PAUSE_S = 3, 5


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
    problem: Exception | None = None
    for _ in range(ATTEMPTS):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:300]
            raise RuntimeError(f"Ollama returned {exc.code} for {path}: {detail}") from exc
        except (TimeoutError, urllib.error.URLError) as exc:
            problem = exc
            time.sleep(PAUSE_S)
    raise RuntimeError(f"No reply from Ollama after {ATTEMPTS} attempts: {problem}") from problem


def _is_empty(message: dict) -> bool:
    return not message.get("tool_calls") and not (message.get("content") or "").strip()


def _dropped_text(body: dict) -> str:
    """The model's own words when Ollama dropped a tool call it could not parse.

    Ollama then returns an empty message and no error, but the token log has the text.
    Some of its engines refuse a token log when tools are given, so it may stay unknown.
    """
    try:
        raw = _post("/api/chat", {**body, "logprobs": True})
    except RuntimeError:
        return ""
    return "".join(t["token"] for t in raw.get("logprobs") or [])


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
                "stream": False, "options": OPTIONS, "keep_alive": "10m", **self._extra}
        blob = json.dumps({"digest": self.digest, **body}, sort_keys=True)
        path = self._cache / f"{hashlib.sha256(blob.encode()).hexdigest()[:32]}.json"
        is_cached = path.exists()
        if is_cached:
            raw = json.loads(path.read_text())
        else:
            raw = _post("/api/chat", body)
            if _is_empty(raw["message"]):
                message = {**raw["message"], "content": _dropped_text(body)}
                raw = {**raw, "message": message, "is_unreadable": True}
            path.write_text(json.dumps(raw))
        nanos = raw.get("prompt_eval_duration", 0) + raw.get("eval_duration", 0)
        return Reply(raw["message"], raw.get("prompt_eval_count", 0),
                     raw.get("eval_count", 0), nanos / 1e9, is_cached,
                     raw.get("is_unreadable", False))
