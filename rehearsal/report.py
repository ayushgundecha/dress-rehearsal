"""The comparisons the project reports, built from recordings.

Two tables:

    comparison       the cheap model first with each check deciding, on the attempts every
                     judge read
    rehearsal curve  routing on history as the gate asks for more clean rehearsals, on
                     every recorded attempt, beside the ceiling an answer key would reach

The command line prints them and the site export writes them, so both show the same numbers.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from rehearsal.judge import Verdict, recorded_check
from rehearsal.policy import (
    Outcome,
    answer_key,
    cascade,
    no_check,
    route_on_history,
    saving_interval,
    single_model,
    summarize,
)
from rehearsal.records import RunRecord


@dataclass(frozen=True)
class Row:
    """One way of serving the tasks, compared with the expensive model doing everything."""

    key: str
    outcome: Outcome
    saved: float  # USD per task
    saved_low: float
    saved_high: float


def judged_attempts(
    cheap: Sequence[RunRecord], verdicts_by_check: Mapping[str, Sequence[Verdict]]
) -> list[RunRecord]:
    """The cheap attempts every check read. With no checks, every attempt."""
    models = {run.model for run in cheap}
    read = [
        {(verdict.task, verdict.trial) for verdict in verdicts if verdict.model in models}
        for verdicts in verdicts_by_check.values()
    ]
    if not read:
        return list(cheap)
    by_all = set.intersection(*read)
    return [run for run in cheap if (run.task, run.trial) in by_all]


def comparison(
    cheap: Sequence[RunRecord],
    expensive: Sequence[RunRecord],
    verdicts_by_check: Mapping[str, Sequence[Verdict]],
    *,
    accept_at: int,
) -> list[Row]:
    """Every way of serving the tasks, scored on the same cheap attempts."""
    attempts = judged_attempts(cheap, verdicts_by_check)
    baseline = single_model(expensive)
    policies: dict[str, Mapping[str, Outcome]] = {
        "expensive-only": baseline,
        "answer-key": cascade(attempts, expensive, answer_key),
        "no-check": cascade(attempts, expensive, no_check),
    }
    for name, verdicts in verdicts_by_check.items():
        policies[name] = cascade(attempts, expensive, recorded_check(verdicts, accept_at=accept_at))
    return [_row(key, per_task, baseline) for key, per_task in policies.items()]


def rehearsal_curve(cheap: Sequence[RunRecord], expensive: Sequence[RunRecord]) -> dict[int, Row]:
    """Routing on history for each number of rehearsals the recorded trials allow."""
    baseline = single_model(expensive)
    trials_per_task: dict[str, set[int]] = {}
    for run in cheap:
        if not run.aborted:
            trials_per_task.setdefault(run.task, set()).add(run.trial)
    most = min(len(trials) for trials in trials_per_task.values()) - 1
    return {
        asked: _row(
            f"history-{asked}",
            route_on_history(cheap, expensive, rehearsals=asked),
            baseline,
        )
        for asked in range(1, most + 1)
    }


def ranking_skill(attempts: Sequence[RunRecord], verdicts: Sequence[Verdict]) -> float:
    """The chance a judge is more confident in a right attempt than in a wrong one.

    Every right attempt is compared with every wrong one, and a tie counts as half. A judge
    that cannot tell them apart scores 0.5.
    """
    confidence = {(verdict.task, verdict.trial): verdict.confidence for verdict in verdicts}
    right = [confidence[run.task, run.trial] for run in attempts if run.passed]
    wrong = [confidence[run.task, run.trial] for run in attempts if not run.passed]
    wins = sum((good > bad) + 0.5 * (good == bad) for good in right for bad in wrong)
    return wins / (len(right) * len(wrong))


def sweep(
    attempts: Sequence[RunRecord], expensive: Sequence[RunRecord], verdicts: Sequence[Verdict]
) -> dict[int, Outcome]:
    """What one judge delivers at every bar from 0, where everything ships, to 100."""
    return {
        accept_at: summarize(
            cascade(attempts, expensive, recorded_check(verdicts, accept_at=accept_at))
        )
        for accept_at in range(101)
    }


def ceiling(cheap: Sequence[RunRecord], expensive: Sequence[RunRecord]) -> Row:
    """The answer key deciding on every recorded attempt: the most any gate could save."""
    return _row("answer-key", cascade(cheap, expensive, answer_key), single_model(expensive))


def _row(key: str, per_task: Mapping[str, Outcome], baseline: Mapping[str, Outcome]) -> Row:
    outcome = summarize(per_task)
    low, high = saving_interval(per_task, baseline)
    return Row(
        key=key,
        outcome=outcome,
        saved=summarize(baseline).cost - outcome.cost,
        saved_low=low,
        saved_high=high,
    )
