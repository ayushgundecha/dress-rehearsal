import json
from pathlib import Path
from typing import Any

import pytest

from rehearsal.automationbench import load_trial
from rehearsal.judge import (
    VIEWS,
    Reply,
    Verdict,
    View,
    append_verdict,
    judge,
    load_verdicts,
    parse_reply,
    recorded_check,
    system_prompt,
    user_prompt,
)
from rehearsal.records import RunRecord, Usage

HAIKU, OPUS = "claude-haiku-5-5", "claude-opus-5-5"
ONE_TOKEN = Usage(input_tokens=1, output_tokens=1)

WRITE = json.dumps(
    {
        "id": "w",
        "name": "api_fetch",
        "arguments": json.dumps({"method": "POST", "url": "u", "body": {"amount": "WRITTEN-500"}}),
    }
)
READ = json.dumps(
    {"id": "r", "name": "api_fetch", "arguments": json.dumps({"method": "GET", "url": "u"})}
)
MESSAGES: tuple[dict[str, Any], ...] = (
    {"role": "system", "content": "STANDING-INSTRUCTIONS"},
    {"role": "user", "content": "THE-REQUEST"},
    {"role": "assistant", "content": "", "tool_calls": [READ, WRITE]},
    {"role": "tool", "tool_call_id": "r", "content": "READ-RESULT"},
    {"role": "tool", "tool_call_id": "w", "content": "{}"},
    {"role": "assistant", "content": "CLOSING-SUMMARY"},
)


def attempt(task: str = "a", model: str = HAIKU, trial: int = 1) -> RunRecord:
    return RunRecord(
        benchmark="test",
        task=task,
        model=model,
        trial=trial,
        passed=False,
        score=0.5,
        aborted=False,
        requests=(),
        messages=MESSAGES,
        end_state={},
    )


def verdict(confidence: int, usage: Usage, **identity: Any) -> Verdict:
    fields: dict[str, Any] = {"task": "a", "model": HAIKU, "trial": 1, "judge": OPUS}
    return Verdict(
        **(fields | identity),
        view="draft",
        reply=json.dumps({"confidence": confidence, "problems": []}),
        usage=usage,
        prompt_sha256="",
    )


@pytest.mark.parametrize(
    ("view", "shown", "hidden"),
    [
        ("summary", {"CLOSING-SUMMARY"}, {"WRITTEN-500", "READ-RESULT"}),
        ("draft", {"WRITTEN-500"}, {"CLOSING-SUMMARY", "READ-RESULT"}),
        ("transcript", {"WRITTEN-500", "READ-RESULT", "CLOSING-SUMMARY"}, set()),
    ],
)
def test_each_view_shows_the_judge_its_own_evidence(
    view: View, shown: set[str], hidden: set[str]
) -> None:
    prompt = user_prompt(view, MESSAGES)

    for marker in {"THE-REQUEST", "STANDING-INSTRUCTIONS"} | shown:
        assert marker in prompt
    for marker in hidden:
        assert marker not in prompt


def test_no_view_shows_a_judge_the_answer_key(tmp_path: Path) -> None:
    # A recording as the harness writes it, with the benchmark's assertions beside the run.
    trial_dir = tmp_path / HAIKU / "trial-1"
    trial_dir.mkdir(parents=True)
    task = {
        "name": "a",
        "passed": False,
        "score": 0.4217,
        "steps": 1,
        "num_model_calls": 1,
        "input_tokens": 1000,
        "output_tokens": 5,
        "messages": list(MESSAGES),
        "end_state": {},
        "assertion_results": [
            {"type": "ASSERTION-TYPE", "passed": False, "params": {"value": "EXPECTED-VALUE"}}
        ],
    }
    export = {"meta": {"model": HAIKU, "max_steps": 50}, "tasks": [task]}
    (trial_dir / "export.json").write_text(json.dumps(export))
    logged = {"task": "a", "request_index": 1, "input_tokens": 1000, "cached_tokens": 0}
    logged |= {"cache_write_tokens": 0, "output_tokens": 5}
    (trial_dir / "requests.jsonl").write_text(json.dumps(logged) + "\n")
    [run] = load_trial(trial_dir)

    for view in VIEWS:
        asked: list[str] = []

        def ask(judge_model: str, system: str, user: str, asked: list[str] = asked) -> Reply:
            asked.extend((system, user))
            return Reply(text='{"confidence": 90, "problems": []}', usage=ONE_TOKEN)

        judge(ask, run, view, OPUS)

        shown = "\n".join(asked)
        assert "THE-REQUEST" in shown
        for secret in ("EXPECTED-VALUE", "ASSERTION-TYPE", "0.4217"):
            assert secret not in shown


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ('The email is right.\n{"confidence": 85, "problems": []}', (85, ())),
        (
            '{"confidence": 0, "problems": ["wrong amount", "no email"]}\n',
            (0, ("wrong amount", "no email")),
        ),
        ('{"confidence": 100}', (100, ())),
        (
            'Looks right.\n\n```json\n{"confidence": 70, "problems": ["no cc"]}\n```',
            (70, ("no cc",)),
        ),
        # The verdict is the last line, so an earlier quoted one does not count.
        ('{"confidence": 90, "problems": []}\nOn reflection I am not sure.', None),
        ('{"confidence": 101, "problems": []}', None),
        ('{"confidence": "high", "problems": []}', None),
        ('{"confidence": true}', None),
        ("I think it is fine.", None),
        ("", None),
    ],
)
def test_reads_the_verdict_from_the_last_line(
    reply: str, expected: tuple[int, tuple[str, ...]] | None
) -> None:
    assert parse_reply(reply) == expected


def test_a_judgement_records_who_was_judged_the_verdict_and_what_it_cost() -> None:
    usage = Usage(input_tokens=1200, output_tokens=80)

    reply = 'Wrong total.\n{"confidence": 20, "problems": ["wrong total"]}'

    def ask(judge_model: str, system: str, user: str) -> Reply:
        assert judge_model == OPUS
        assert (system, user) == (system_prompt("draft"), user_prompt("draft", MESSAGES))
        return Reply(text=reply, usage=usage)

    recorded = judge(ask, attempt(task="finance.x", trial=3), "draft", OPUS)

    assert (recorded.task, recorded.model, recorded.trial) == ("finance.x", HAIKU, 3)
    assert (recorded.view, recorded.judge) == ("draft", OPUS)
    assert (recorded.confidence, recorded.problems, recorded.parsed) == (20, ("wrong total",), True)
    assert recorded.usage == usage


def test_a_reply_without_a_verdict_rejects_the_attempt() -> None:
    def ask(judge_model: str, system: str, user: str) -> Reply:
        return Reply(text="It looks fine to me.", usage=Usage(input_tokens=10, output_tokens=5))

    recorded = judge(ask, attempt(), "summary", HAIKU)

    assert (recorded.confidence, recorded.parsed) == (0, False)


def test_a_recorded_check_accepts_at_its_threshold_and_charges_for_the_judge() -> None:
    # Opus list price: 10,000 input tokens at $4 per million is $0.04, and 500 output tokens
    # at $20 per million is $0.01.
    usage = Usage(input_tokens=10_000, output_tokens=500)
    verdicts = [verdict(50, usage, task="edge"), verdict(49, usage, task="below")]

    check = recorded_check(verdicts, accept_at=50)
    edge, below = check(attempt(task="edge")), check(attempt(task="below"))

    assert (edge.accepted, below.accepted) == (True, False)
    # Reading an attempt costs the same whether or not it is then accepted.
    assert edge.cost == pytest.approx(0.05)
    assert below.cost == pytest.approx(0.05)


def test_a_recorded_check_only_speaks_for_the_attempt_it_read() -> None:
    usage = Usage(input_tokens=1, output_tokens=1)
    check = recorded_check([verdict(90, usage, trial=1), verdict(10, usage, trial=2)], accept_at=50)

    assert check(attempt(trial=1)).accepted is True
    assert check(attempt(trial=2)).accepted is False
    with pytest.raises(LookupError):
        check(attempt(trial=3))
    with pytest.raises(LookupError):
        check(attempt(model=OPUS))


def test_verdicts_round_trip_through_their_file(tmp_path: Path) -> None:
    path = tmp_path / "checks" / "draft.jsonl"
    first = verdict(70, Usage(input_tokens=5, cache_read_tokens=3, output_tokens=2))
    second = verdict(10, Usage(input_tokens=1, output_tokens=1), trial=2)

    assert load_verdicts(path) == []
    append_verdict(path, first)
    append_verdict(path, second)

    assert load_verdicts(path) == [first, second]
