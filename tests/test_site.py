import json
from typing import Any

import pytest

from rehearsal.automationbench import AnswerKey
from rehearsal.judge import Verdict
from rehearsal.records import RunRecord, Usage
from rehearsal.site import site_data

HAIKU, OPUS = "claude-haiku-5-5", "claude-opus-5-5"
WRITE = json.dumps(
    {
        "id": "w",
        "name": "api_fetch",
        "arguments": json.dumps(
            {"method": "post", "url": "https://slack.com/post", "body": {"n": 1}}
        ),
    }
)
MESSAGES: tuple[dict[str, Any], ...] = (
    {"role": "user", "content": "Post the total."},
    {"role": "assistant", "content": "", "tool_calls": [WRITE]},
    {"role": "tool", "tool_call_id": "w", "content": "{}"},
    {"role": "assistant", "content": "Posted."},
)


def run(model: str, task: str, trial: int, *, passed: bool, output_tokens: int) -> RunRecord:
    return RunRecord(
        benchmark="test",
        task=task,
        model=model,
        trial=trial,
        passed=passed,
        score=float(passed),
        aborted=False,
        requests=(Usage(input_tokens=0, output_tokens=output_tokens),),
        messages=MESSAGES,
        end_state={},
    )


def verdict(task: str, trial: int, confidence: int) -> Verdict:
    return Verdict(
        task=task,
        model=HAIKU,
        trial=trial,
        view="transcript",
        judge=OPUS,
        reply=json.dumps({"confidence": confidence, "problems": ["one"]}),
        # $0.04 of input and $0.01 of output at Opus list prices.
        usage=Usage(input_tokens=10_000, output_tokens=500),
        prompt_sha256="",
    )


def test_a_scene_carries_its_own_attempt_verdicts_answer_key_and_redo_price() -> None:
    cheap = [
        run(HAIKU, "a", 1, passed=False, output_tokens=2_000_000),  # $1.00
        run(HAIKU, "a", 2, passed=True, output_tokens=2_000_000),
    ]
    # Opus's two runs of the task cost $10 and $30, and one of them is right.
    expensive = [
        run(OPUS, "a", 1, passed=True, output_tokens=500_000),
        run(OPUS, "a", 2, passed=False, output_tokens=1_500_000),
    ]
    verdicts = {"lead": [verdict("a", 1, 50), verdict("a", 2, 49)]}
    failed = {"type": "slack_message_sent", "params": {"channel": "x"}, "passed": False}

    data = site_data(
        cheap,
        expensive,
        verdicts,
        answer_keys=lambda attempt: AnswerKey(scored=4, passed=3, failed=(failed,)),
        scenes=[("a", 1)],
        accept_at=50,
    )

    [scene] = data["scenes"]
    assert (scene["task"], scene["trial"], scene["request"]) == ("a", 1, "Post the total.")
    assert scene["understudy"]["cost"] == pytest.approx(1.0)
    assert scene["understudy"]["summary"] == "Posted."
    assert scene["understudy"]["changes"] == [
        {"method": "POST", "url": "https://slack.com/post", "body": {"n": 1}}
    ]
    # Only the verdict on this trial, accepted because 50 reaches the bar of 50.
    [conductor] = scene["conductors"]
    assert (conductor["check"], conductor["confidence"], conductor["accepted"]) == (
        "lead",
        50,
        True,
    )
    assert conductor["cost"] == pytest.approx(0.05)
    assert scene["answerKey"] == {
        "passed": False,
        "scored": 4,
        "scoredPassed": 3,
        "failed": [{"type": "slack_message_sent", "params": {"channel": "x"}}],
    }
    assert scene["principal"]["meanCost"] == pytest.approx(20.0)
    assert (scene["principal"]["passed"], scene["principal"]["runs"]) == (1, 2)
    # The tables come along, and the task sheet lists each model's trials in order.
    assert [row["key"] for row in data["comparison"]] == [
        "expensive-only",
        "answer-key",
        "no-check",
        "lead",
    ]
    # One rehearsal is all two trials allow. Trial 1 failed and has a pass behind it, so
    # Haiku serves it for $1 and is wrong; trial 2 has a failure behind it, so Opus serves
    # it for $20. That is $10.50 a task against $20 for Opus alone.
    [gate] = data["rehearsalCurve"]
    assert gate["rehearsals"] == 1
    assert (gate["cost"], gate["saved"], gate["shippedErrors"]) == pytest.approx((10.5, 9.5, 0.5))
    # With the answer key, trial 2 ships for $1 and trial 1 is redone for $1 + $20.
    assert data["ceiling"]["cost"] == pytest.approx(11.0)
    # With one rehearsal, only the take with a pass behind it goes to Haiku: half of them.
    assert data["tasks"] == [
        {"task": "a", "cheap": [False, True], "expensive": [True, False], "handed": [0.5]}
    ]
    # The judge gave the wrong take 50 and the right take 49, so it ranks them backwards.
    [check] = data["checks"]
    assert (check["check"], check["rankingSkill"], check["unreadable"]) == ("lead", 0.0, 0)
    assert check["readCost"] == pytest.approx(0.05)
    by_bar = {point["acceptAt"]: point for point in check["sweep"]}
    assert sorted(by_bar) == list(range(101))
    # At a bar of 50 only the wrong take ships; at 49 both do; at 51 neither does.
    assert [by_bar[bar]["shippedErrors"] for bar in (49, 50, 51)] == [0.5, 0.5, 0.0]
    assert [by_bar[bar]["fallbacks"] for bar in (49, 50, 51)] == [0.0, 0.5, 1.0]
