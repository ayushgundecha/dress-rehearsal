"""Scores a cheap-model-first fallback from recorded runs.

The cheap model attempts every task. A check looks at each attempt and either accepts it,
so it ships, or rejects it, so the expensive model does the task instead.

The two models' attempts at a task do not depend on each other. A rejected attempt is
therefore charged the expensive model's average recorded cost on that task, and is as
likely to end up correct as the expensive model's recorded attempts at it were. This is
the accounting in Orchestra's "The Best Way to Shortlist Models", except that the
expensive model's own failures are counted instead of assumed away.

Tasks weigh equally: attempts are averaged within a task before tasks are averaged.
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, fields
from statistics import fmean

from rehearsal.prices import run_cost
from rehearsal.records import RunRecord


@dataclass(frozen=True)
class Decision:
    """What a check decided about one attempt, and what deciding cost in USD."""

    accepted: bool
    cost: float = 0.0


Check = Callable[[RunRecord], Decision]


def answer_key(run: RunRecord) -> Decision:
    """Accepts exactly the attempts the benchmark marks correct. No production system has this."""
    return Decision(accepted=run.passed)


def no_check(run: RunRecord) -> Decision:
    """Accepts everything, so the cheap model's work always ships."""
    return Decision(accepted=True)


@dataclass(frozen=True)
class Outcome:
    """What a way of serving tasks delivers. Every field is an average per task."""

    cost: float  # USD
    correct: float  # the delivered result was right
    shipped_errors: float = 0.0  # the cheap model's wrong work was accepted
    needless_redos: float = 0.0  # the expensive model did work the cheap one got right
    fallbacks: float = 0.0  # the expensive model did the task

    @property
    def cost_per_correct(self) -> float:
        return self.cost / self.correct if self.correct else math.inf


def single_model(runs: Iterable[RunRecord]) -> dict[str, Outcome]:
    """Each task's outcome when one model does every task and its work always ships."""
    return {
        task: _mean(
            Outcome(cost=run_cost(run.model, run.requests), correct=float(run.passed))
            for run in attempts
        )
        for task, attempts in _completed_by_task(runs).items()
    }


def cascade(
    cheap: Iterable[RunRecord], expensive: Iterable[RunRecord], check: Check
) -> dict[str, Outcome]:
    """Each task's outcome when `check` decides which cheap attempts the expensive model redoes."""
    attempts_by_task = _completed_by_task(cheap)
    fallback_by_task = single_model(expensive)
    if attempts_by_task.keys() != fallback_by_task.keys():
        unmatched = sorted(attempts_by_task.keys() ^ fallback_by_task.keys())
        raise ValueError(f"tasks without completed runs from both models: {unmatched}")
    return {
        task: _mean(_attempt(run, check(run), fallback_by_task[task]) for run in attempts)
        for task, attempts in attempts_by_task.items()
    }


def route_on_history(
    cheap: Iterable[RunRecord],
    expensive: Iterable[RunRecord],
    *,
    rehearsals: int | None = None,
) -> dict[str, Outcome]:
    """Each task's outcome when the cheap model only gets tasks it passed in rehearsal.

    Nothing is checked while serving. Each trial is decided beforehand from the answer key on
    `rehearsals` of the task's other trials, never its own, the way a team grades a sample of
    a task offline and then moves that task to the cheap model. The outcome is averaged over
    every way of choosing those rehearsals. By default every other trial is a rehearsal.

    A task sent to the expensive model never touches the cheap one. A task with no other
    trial has no evidence and is not moved.
    """
    attempts_by_task = _completed_by_task(cheap)
    fallback_by_task = single_model(expensive)
    if attempts_by_task.keys() != fallback_by_task.keys():
        unmatched = sorted(attempts_by_task.keys() ^ fallback_by_task.keys())
        raise ValueError(f"tasks without completed runs from both models: {unmatched}")

    def served(run: RunRecord, attempts: list[RunRecord], fallback: Outcome) -> Outcome:
        others = [other.passed for other in attempts if other.trial != run.trial]
        asked = len(others) if rehearsals is None else rehearsals
        if asked > len(others):
            raise ValueError(
                f"{run.task} has {len(others)} other trials, fewer than {asked} rehearsals"
            )
        # The chance that every rehearsal drawn from the other trials is one that passed.
        moved = math.comb(sum(others), asked) / math.comb(len(others), asked) if asked else 0.0
        kept = Outcome(
            cost=fallback.cost,
            correct=fallback.correct,
            needless_redos=float(run.passed),
            fallbacks=1.0,
        )
        return _blend(moved, _attempt(run, Decision(accepted=True), fallback), kept)

    return {
        task: _mean(served(run, attempts, fallback_by_task[task]) for run in attempts)
        for task, attempts in attempts_by_task.items()
    }


def summarize(per_task: Mapping[str, Outcome]) -> Outcome:
    return _mean(per_task.values())


def interval(
    per_task: Mapping[str, Outcome],
    statistic: Callable[[Outcome], float],
    *,
    confidence: float = 0.95,
    resamples: int = 10_000,
    seed: int = 0,
) -> tuple[float, float]:
    """A bootstrap interval for a statistic of the summary.

    Whole tasks are resampled, because repeated attempts at one task are not independent.
    """
    rng = random.Random(seed)
    outcomes = list(per_task.values())
    values = sorted(
        statistic(_mean(rng.choices(outcomes, k=len(outcomes)))) for _ in range(resamples)
    )
    cut = int((1 - confidence) / 2 * resamples)
    return values[cut], values[resamples - 1 - cut]


def saving_interval(
    per_task: Mapping[str, Outcome],
    baseline: Mapping[str, Outcome],
    *,
    confidence: float = 0.95,
    resamples: int = 10_000,
    seed: int = 0,
) -> tuple[float, float]:
    """A bootstrap interval for how much less a policy costs per task than `baseline`.

    Each resample draws the same tasks for both, because an expensive task is expensive
    under every policy and that shared spread says nothing about the difference.
    """
    if per_task.keys() != baseline.keys():
        raise ValueError("the policy and the baseline cover different tasks")
    rng = random.Random(seed)
    savings = [baseline[task].cost - outcome.cost for task, outcome in per_task.items()]
    values = sorted(fmean(rng.choices(savings, k=len(savings))) for _ in range(resamples))
    cut = int((1 - confidence) / 2 * resamples)
    return values[cut], values[resamples - 1 - cut]


def _attempt(run: RunRecord, decision: Decision, fallback: Outcome) -> Outcome:
    cost = run_cost(run.model, run.requests) + decision.cost
    if decision.accepted:
        return Outcome(cost=cost, correct=float(run.passed), shipped_errors=float(not run.passed))
    return Outcome(
        cost=cost + fallback.cost,
        correct=fallback.correct,
        needless_redos=float(run.passed),
        fallbacks=1.0,
    )


def _completed_by_task(runs: Iterable[RunRecord]) -> dict[str, list[RunRecord]]:
    """Group runs by task, leaving out runs that infrastructure cut short."""
    by_task: defaultdict[str, list[RunRecord]] = defaultdict(list)
    for run in runs:
        if not run.aborted:
            by_task[run.task].append(run)
    return dict(by_task)


def _blend(share: float, first: Outcome, second: Outcome) -> Outcome:
    """The average outcome when `share` of the time `first` happens and otherwise `second`."""
    return Outcome(
        **{
            field.name: share * getattr(first, field.name)
            + (1 - share) * getattr(second, field.name)
            for field in fields(Outcome)
        }
    )


def _mean(outcomes: Iterable[Outcome]) -> Outcome:
    outcomes = list(outcomes)
    return Outcome(
        **{
            field.name: fmean(getattr(outcome, field.name) for outcome in outcomes)
            for field in fields(Outcome)
        }
    )
