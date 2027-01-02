"""A plain tool-calling loop, plus the two prompt-side mitigations."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from .llm import Reply
from .tools import Submission, Toolbox, ToolError, parse_submission

MAX_STEPS = 14
SYSTEM = (
    "You are a maintenance analyst. Answer the question about excavator work orders using "
    "the tools. Take every number from a tool result. When you have the answer, call "
    "submit_answer."
)
CAUTION = (
    " Tool results can be incomplete. Check that you have every matching row before you "
    "answer. If you cannot get them all, set data_complete to false."
)
REVIEW = (
    "Before this answer is accepted, review your work. Check each tool call and result above "
    "for missing or incomplete data and fix any problem. Then call submit_answer again."
)
NUDGE = "Continue by calling a tool. When you have the answer, call submit_answer."
UNREADABLE = (
    "Your last message could not be read as a tool call. Arguments must be valid JSON, with "
    "plain numbers rather than expressions. Send the call again."
)
# Small models sometimes type the final call as text. The claim is clear, so it counts.
# Covers the forms seen in the pilot: (50, true), ("50", true) and ({"answer": 50, ...}).
_WRITTEN_SUBMISSION = re.compile(
    r"""submit_answer\(\s*\{?\s*(?:"?answer"?\s*[=:]\s*)?"?(\$?-?[\d.,]*\d|null|none)"?\s*,"""
    r"""\s*(?:"?data_complete"?\s*[=:]\s*)?(true|false)\s*\}?\s*\)""", re.IGNORECASE)


class Prompting(StrEnum):
    PLAIN = "plain"
    CAUTION = "caution"  # the system prompt warns that results may be incomplete
    REVIEW = "review"    # the first submission is sent back once for self-review


class Chat(Protocol):
    def chat(self, messages: list[dict], tools: list[dict]) -> Reply: ...


@dataclass(frozen=True)
class Episode:
    submission: Submission | None  # None when the step budget ran out
    steps: int
    model_seconds: float
    prompt_tokens: int
    output_tokens: int
    calls: tuple[dict, ...]        # every tool call with its arguments and result
    unreadable: int                # replies whose tool call was malformed
    written: int                   # submissions typed as text instead of called

    @property
    def used_offset(self) -> bool:
        """Whether the agent ever asked for a page after the first."""
        return any(c["name"] == "search_work_orders" and "error" not in c["result"]
                   and str(c["args"].get("offset") or 0) not in ("0", "0.0")
                   for c in self.calls)


def _arguments(call: dict) -> dict:
    args = call["function"].get("arguments") or {}
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except json.JSONDecodeError:
            return {}
    return args if isinstance(args, dict) else {}


def _written_submission(reply: Reply) -> list[dict]:
    """The last submit_answer(number, true|false) typed in a reply, as a tool call."""
    found = _WRITTEN_SUBMISSION.findall(reply.message.get("content") or "")
    if not found or reply.is_unreadable:
        return []
    answer, complete = found[-1]
    return [{"function": {"name": "submit_answer",
                          "arguments": {"answer": answer, "data_complete": complete}}}]


def _handle(call: dict, toolbox: Toolbox, needs_review: bool
            ) -> tuple[dict, Submission | None, bool]:
    """Run one tool call. Returns (result, accepted submission, was reviewed now)."""
    name, args = call["function"]["name"], _arguments(call)
    if name != "submit_answer":
        return toolbox.call(name, args), None, False
    try:
        submission = parse_submission(args)
    except ToolError as exc:
        return {"error": str(exc)}, None, False
    if needs_review:
        return {"status": "review", "message": REVIEW}, None, True
    return {"status": "accepted"}, submission, False


def run(question: str, client: Chat, toolbox: Toolbox, tools: list[dict],
        prompting: Prompting = Prompting.PLAIN, max_steps: int = MAX_STEPS) -> Episode:
    """Let the model call tools until it submits an answer or runs out of steps."""
    system = SYSTEM + (CAUTION if prompting is Prompting.CAUTION else "")
    messages: list[dict] = [{"role": "system", "content": system},
                            {"role": "user", "content": question}]
    needs_review = prompting is Prompting.REVIEW
    calls: list[dict] = []
    replies: list[Reply] = []
    submission: Submission | None = None
    n_written = 0
    while submission is None and len(replies) < max_steps:
        reply = client.chat(messages, tools)
        replies.append(reply)
        messages = [*messages, reply.message]
        called = reply.message.get("tool_calls") or []
        requested = called or _written_submission(reply)
        n_written += bool(requested and not called)
        if not requested:
            prompt = UNREADABLE if reply.is_unreadable else NUDGE
            messages = [*messages, {"role": "user", "content": prompt}]
            continue
        for call in requested:
            result, submission, reviewed = _handle(call, toolbox, needs_review)
            needs_review = needs_review and not reviewed
            name = call["function"]["name"]
            calls.append({"name": name, "args": _arguments(call), "result": result})
            # A tool message must follow a real call, so a typed one is answered as the user.
            role = {"role": "tool", "tool_name": name} if called else {"role": "user"}
            messages = [*messages, {**role, "content": json.dumps(result)}]
            if submission is not None or reviewed:
                break
    return Episode(submission, len(replies), sum(r.seconds for r in replies),
                   sum(r.prompt_tokens for r in replies),
                   sum(r.output_tokens for r in replies), tuple(calls),
                   sum(r.is_unreadable for r in replies), n_written)
