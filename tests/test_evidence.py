import base64
import json
from typing import Any

from rehearsal import evidence


def call(call_id: str, name: str, **arguments: Any) -> str:
    # The harness exports each tool call as a JSON string with JSON-string arguments.
    return json.dumps({"id": call_id, "name": name, "arguments": json.dumps(arguments)})


def result(call_id: str, content: str) -> dict[str, Any]:
    return {"role": "tool", "tool_call_id": call_id, "content": content}


SHEET = "https://sheets.example/values/A1"
MAIL = "https://gmail.example/messages/send"

SESSION: list[dict[str, Any]] = [
    {"role": "system", "content": "You are a workflow automation agent."},
    {"role": "user", "content": "Move $500 to Marketing and tell the team."},
    {
        "role": "assistant",
        "content": "Looking up the budget.",
        "tool_calls": [
            call("docs", "api_search", query="sheets update"),
            call("read", "api_fetch", method="GET", url=SHEET),
            call("refused", "api_fetch", method="POST", url=SHEET, body={"values": [["$400"]]}),
            call("write", "api_fetch", method="put", url=SHEET, body={"values": [["$500"]]}),
        ],
    },
    # Results arrive in a different order from the calls.
    result("write", '{"updatedCells": 1}'),
    result("refused", '{"error": {"code": 404, "message": "No handler for POST"}}'),
    result("read", '{"values": [["$0"]]}'),
    result("docs", '{"results": [{"id": "sheets.values.update"}]}'),
    {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            call(
                "mail",
                "api_fetch",
                method="POST",
                url=MAIL,
                body={
                    "raw": base64.urlsafe_b64encode(b"To: team@example.com\n\nMoved $500.").decode()
                },
            )
        ],
    },
    result("mail", '{"id": "m1"}'),
    {"role": "assistant", "content": "All done: moved $500 and told the team."},
]


def test_the_draft_is_the_writes_a_service_accepted_in_order() -> None:
    writes = evidence.staged_writes(SESSION)

    # Not the documentation lookup, not the read, and not the write the service refused.
    assert [(write.arguments["url"], write.result) for write in writes] == [
        (SHEET, '{"updatedCells": 1}'),
        (MAIL, '{"id": "m1"}'),
    ]
    assert writes[0].arguments["body"] == {"values": [["$500"]]}


def test_the_draft_shows_changes_and_nothing_the_agent_read_or_said() -> None:
    draft = evidence.render_draft(SESSION)

    assert "Change 1 of 2" in draft and "Change 2 of 2" in draft
    assert "$500" in draft
    # An email body is shown as text, not as the base64 the API takes.
    assert "To: team@example.com" in draft
    assert '[["$0"]]' not in draft  # what the read returned
    assert "$400" not in draft  # the refused write
    assert "All done" not in draft  # the agent's own summary


def test_an_attempt_that_changed_nothing_has_an_empty_draft() -> None:
    assert evidence.staged_writes(SESSION[:2]) == []
    assert evidence.render_draft(SESSION[:2]) == "The agent made no changes."


def test_the_transcript_keeps_what_the_agent_read_but_not_api_documentation() -> None:
    transcript = evidence.render_transcript(SESSION)

    assert '[["$0"]]' in transcript
    assert "No handler for POST" in transcript
    assert "All done: moved $500" in transcript
    assert "sheets.values.update" not in transcript


def test_request_instructions_and_summary_come_from_their_own_messages() -> None:
    assert evidence.instructions(SESSION) == "You are a workflow automation agent."
    assert evidence.request(SESSION) == "Move $500 to Marketing and tell the team."
    assert evidence.final_message(SESSION) == "All done: moved $500 and told the team."
    # A run that stopped on a tool result never summed up.
    assert evidence.final_message(SESSION[:-1]) == ""
