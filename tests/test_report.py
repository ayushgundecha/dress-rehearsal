import json

from rehearsal.judge import Verdict
from rehearsal.records import RunRecord, Usage
from rehearsal.report import ranking_skill

HAIKU, OPUS = "claude-haiku-5-5", "claude-opus-5-5"


def attempt(trial: int, *, passed: bool) -> RunRecord:
    return RunRecord(
        benchmark="test",
        task="a",
        model=HAIKU,
        trial=trial,
        passed=passed,
        score=float(passed),
        aborted=False,
        requests=(),
        messages=(),
        end_state={},
    )


def verdict(trial: int, confidence: int) -> Verdict:
    return Verdict(
        task="a",
        model=HAIKU,
        trial=trial,
        view="draft",
        judge=OPUS,
        reply=json.dumps({"confidence": confidence}),
        usage=Usage(input_tokens=1, output_tokens=1),
        prompt_sha256="",
    )


def test_ranking_skill_compares_every_right_attempt_with_every_wrong_one() -> None:
    attempts = [
        attempt(1, passed=True),
        attempt(2, passed=True),
        attempt(3, passed=False),
        attempt(4, passed=False),
    ]
    # Right attempts score 80 and 50; wrong ones score 50 and 20.
    verdicts = [verdict(1, 80), verdict(2, 50), verdict(3, 50), verdict(4, 20)]

    # 80 beats both wrong ones, 50 beats the 20 and ties the 50: 3.5 of 4 pairs.
    assert ranking_skill(attempts, verdicts) == 3.5 / 4
