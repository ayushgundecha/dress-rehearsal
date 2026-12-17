"""What a check may read about an attempt, as text.

Everything here is built from the attempt's conversation alone. The benchmark's verdict,
score and assertions are not arguments to anything in this module, so a check that reads
only what this module renders cannot lean on the answer key.

Two views of an attempt:

    transcript  everything the agent said, called and got back, except API documentation
    draft       only the changes it made: the write requests a service accepted

The draft is what a layer that holds an agent's writes before they take effect would have
in hand. It is a small fraction of the transcript, and it leaves out what the agent read.
"""

from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

Message = Mapping[str, Any]

# AutomationBench's one tool for calling a service. Every change to the world goes through it.
_FETCH_TOOL = "api_fetch"
# Its tool for looking up API documentation. The results say nothing about the company's data.
_DOCS_TOOL = "api_search"
_READ_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
# A tool result longer than this is cut in the transcript view; search results run to pages.
_TRANSCRIPT_RESULT_LIMIT = 6_000
# A service's reply to a write mostly echoes the write back.
_DRAFT_RESULT_LIMIT = 300


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: Mapping[str, Any]
    result: str

    @property
    def is_write(self) -> bool:
        """A request that asked a service to change something."""
        method = str(self.arguments.get("method", "GET")).upper()
        return self.name == _FETCH_TOOL and method not in _READ_METHODS

    @property
    def was_refused(self) -> bool:
        return self.result.lstrip().startswith('{"error"')


def instructions(messages: Sequence[Message]) -> str:
    """The standing instructions the agent worked under."""
    return "\n\n".join(_text(message) for message in messages if message["role"] == "system")


def request(messages: Sequence[Message]) -> str:
    """What the user asked for."""
    return "\n\n".join(_text(message) for message in messages if message["role"] == "user")


def tool_calls(messages: Sequence[Message]) -> list[ToolCall]:
    """Every tool call in order, paired with what came back."""
    results = {
        message["tool_call_id"]: _text(message) for message in messages if message["role"] == "tool"
    }
    return [
        ToolCall(
            name=call["name"],
            arguments=_arguments(call["arguments"]),
            result=results.get(call["id"], ""),
        )
        for message in messages
        for call in _calls(message)
    ]


def staged_writes(messages: Sequence[Message]) -> list[ToolCall]:
    """The writes a service accepted, in order. Refused writes changed nothing."""
    return [call for call in tool_calls(messages) if call.is_write and not call.was_refused]


def final_message(messages: Sequence[Message]) -> str:
    """The agent's closing summary, or nothing if it stopped mid-work."""
    last = messages[-1]
    return _text(last) if last["role"] == "assistant" else ""


def render_draft(messages: Sequence[Message]) -> str:
    writes = staged_writes(messages)
    if not writes:
        return "The agent made no changes."
    return "\n\n".join(
        f"Change {number} of {len(writes)}\n"
        f"{_readable(_decoded(call.arguments))}\n"
        f"Service replied: {_cut(call.result, _DRAFT_RESULT_LIMIT)}"
        for number, call in enumerate(writes, start=1)
    )


def render_transcript(messages: Sequence[Message]) -> str:
    results = {
        message["tool_call_id"]: _text(message) for message in messages if message["role"] == "tool"
    }
    parts = []
    for message in messages:
        if message["role"] != "assistant":
            continue
        if text := _text(message):
            parts.append(f"Agent: {text}")
        for call in _calls(message):
            arguments = _readable(_decoded(_arguments(call["arguments"])))
            if call["name"] == _DOCS_TOOL:
                result = "[API documentation, left out]"
            else:
                result = _cut(results.get(call["id"], ""), _TRANSCRIPT_RESULT_LIMIT)
            parts.append(f"Agent called {call['name']}\n{arguments}\nResult: {result}")
    return "\n\n".join(parts)


def _calls(message: Message) -> Iterable[Mapping[str, Any]]:
    # The harness exports each tool call as a JSON string.
    for call in message.get("tool_calls") or ():
        yield json.loads(call) if isinstance(call, str) else call


def _arguments(raw: str | Mapping[str, Any]) -> Mapping[str, Any]:
    if not isinstance(raw, str):
        return raw
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {"unparsed": raw}
    return parsed if isinstance(parsed, dict) else {"unparsed": raw}


def _text(message: Message) -> str:
    content = message.get("content")
    if content is None:
        return ""
    return content if isinstance(content, str) else json.dumps(content)


def _decoded(value: Any) -> Any:
    """Replace base64 email bodies with their text, which is what a reader needs to see."""
    if isinstance(value, Mapping):
        return {
            key: _from_base64(item) if key == "raw" and isinstance(item, str) else _decoded(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_decoded(item) for item in value]
    return value


def _from_base64(text: str) -> str:
    try:
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return text


def _readable(value: Any) -> str:
    return json.dumps(value, indent=1, ensure_ascii=False)


def _cut(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return f"{text[:limit]} [cut: {len(text) - limit} more characters]"
