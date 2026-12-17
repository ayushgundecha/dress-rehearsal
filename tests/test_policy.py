"""Expected outcomes here are worked out by hand in the comments, not taken from the code."""

import math
from dataclasses import astuple

import pytest

from rehearsal.policy import (
    Check,
    Decision,
    Outcome,
    answer_key,
    cascade,
    interval,
    no_check,
    route_on_history,
    saving_interval,
    single_model,
    summarize,
)
from rehearsal.records import RunRecord, Usage

HAIKU, OPUS = "claude-haiku-5-5", "claude-opus-5-5"
# Output tokens that cost one dollar at Anthropic's list prices of $0.50 and $20 per million.
TOKENS_PER_DOLLAR = {HAIKU: 2_000_000, OPUS: 50_000}


def run(
    model: str, task: str, *, passed: bool, dollars: float, trial: int = 1, aborted: bool = False
) -> RunRecord:
    usage = Usage(input_tokens=0, output_tokens=round(dollars * TOKENS_PER_DOLLAR[model]))
    return RunRecord(
        benchmark="test",
        task=task,
        model=model,
        trial=trial,
        passed=passed,
        score=float(passed),
        aborted=aborted,
        requests=(usage,),
        messages=(),
        end_state={},
    )


def assert_outcome(actual: Outcome, expected: Outcome) -> None:
    assert astuple(actual) == pytest.approx(astuple(expected))


# Haiku gets task a right for $1 and task b wrong for $2.
CHEAP = [
    run(HAIKU, "a", passed=True, dollars=1),
    run(HAIKU, "b", passed=False, dollars=2),
]
# Opus gets a right for $10. On b it is right once for $20 and wrong once for $40,
# so a fallback on b costs $30 on average and is right half the time.
EXPENSIVE = [
    run(OPUS, "a", passed=True, dollars=10),
    run(OPUS, "b", passed=True, dollars=20, trial=1),
    run(OPUS, "b", passed=False, dollars=40, trial=2),
]


def reject_everything_for_a_quarter(run: RunRecord) -> Decision:
    return Decision(accepted=False, cost=0.25)


def always_wrong(run: RunRecord) -> Decision:
    return Decision(accepted=not run.passed)


@pytest.mark.parametrize(
    ("check", "expected"),
    [
        # a ships for $1. b is redone: $2 + $30, right half the time.
        pytest.param(answer_key, Outcome(cost=16.5, correct=0.75, fallbacks=0.5), id="answer key"),
        # Both ship: $1 and $2. b's wrong work reaches the customer.
        pytest.param(no_check, Outcome(cost=1.5, correct=0.5, shipped_errors=0.5), id="no check"),
        # Both are redone: $1 + $0.25 + $10 and $2 + $0.25 + $30. a's redo was needless.
        pytest.param(
            reject_everything_for_a_quarter,
            Outcome(cost=21.75, correct=0.75, needless_redos=0.5, fallbacks=1.0),
            id="rejects everything",
        ),
        # a is redone needlessly for $1 + $10. b's wrong work ships for $2.
        pytest.param(
            always_wrong,
            Outcome(cost=6.5, correct=0.5, shipped_errors=0.5, needless_redos=0.5, fallbacks=0.5),
            id="always wrong",
        ),
    ],
)
def test_cascade(check: Check, expected: Outcome) -> None:
    assert_outcome(summarize(cascade(CHEAP, EXPENSIVE, check)), expected)


def test_one_model_doing_every_task() -> None:
    # a costs $10 and is right. b costs $30 on average and is right half the time.
    assert_outcome(summarize(single_model(EXPENSIVE)), Outcome(cost=20, correct=0.75))


def test_tasks_weigh_equally_however_many_attempts_each_has() -> None:
    cheap = [
        run(HAIKU, "a", passed=True, dollars=1, trial=1),
        run(HAIKU, "a", passed=True, dollars=1, trial=2),
        run(HAIKU, "a", passed=False, dollars=1, trial=3),
        run(HAIKU, "b", passed=True, dollars=1),
    ]
    expensive = [run(OPUS, "a", passed=True, dollars=10), run(OPUS, "b", passed=True, dollars=10)]

    outcome = summarize(cascade(cheap, expensive, no_check))

    # A third of a's attempts ship wrong and none of b's: (1/3 + 0) / 2.
    # Averaging the four attempts directly would give 1/4.
    assert outcome.shipped_errors == pytest.approx(1 / 6)


def test_runs_cut_short_by_infrastructure_are_left_out() -> None:
    cheap = [
        run(HAIKU, "a", passed=True, dollars=1, trial=1),
        run(HAIKU, "a", passed=False, dollars=5, trial=2, aborted=True),
    ]
    expensive = [
        run(OPUS, "a", passed=True, dollars=10, trial=1),
        run(OPUS, "a", passed=False, dollars=90, trial=2, aborted=True),
    ]

    assert_outcome(summarize(cascade(cheap, expensive, no_check)), Outcome(cost=1, correct=1))
    assert_outcome(
        summarize(cascade(cheap, expensive, reject_everything_for_a_quarter)),
        Outcome(cost=11.25, correct=1, needless_redos=1, fallbacks=1),
    )


@pytest.mark.parametrize(
    ("cheap_tasks", "expensive_tasks"),
    [
        pytest.param(["a", "b"], ["a"], id="no fallback recorded"),
        pytest.param(["a"], ["a", "b"], id="no cheap attempt recorded"),
    ],
)
def test_both_models_must_have_completed_runs_of_the_same_tasks(
    cheap_tasks: list[str], expensive_tasks: list[str]
) -> None:
    cheap = [run(HAIKU, task, passed=True, dollars=1) for task in cheap_tasks]
    expensive = [run(OPUS, task, passed=True, dollars=10) for task in expensive_tasks]

    with pytest.raises(ValueError, match=r"\['b'\]"):
        cascade(cheap, expensive, no_check)


def test_cost_per_correct_task() -> None:
    assert Outcome(cost=16.5, correct=0.75).cost_per_correct == pytest.approx(22)
    assert Outcome(cost=1, correct=0).cost_per_correct == math.inf


def test_interval_has_no_width_when_every_task_is_the_same() -> None:
    per_task = {task: Outcome(cost=3, correct=1) for task in "abc"}

    assert interval(per_task, lambda outcome: outcome.cost, resamples=500) == (3, 3)


def test_interval_comes_from_resampling_tasks() -> None:
    per_task = {"a": Outcome(cost=1, correct=0), "b": Outcome(cost=1, correct=1)}

    # Drawing two tasks with replacement gives a mean of 0 a quarter of the time, 0.5 half
    # the time and 1 a quarter of the time, so the middle 95% runs from 0 to 1.
    assert interval(per_task, lambda outcome: outcome.correct, resamples=2000) == (0, 1)
    # A 40% interval cuts 30% from each end, which leaves only the 0.5s.
    assert interval(per_task, lambda outcome: outcome.correct, confidence=0.4, resamples=2000) == (
        0.5,
        0.5,
    )


def test_routing_on_history_decides_each_trial_from_the_other_trials() -> None:
    cheap = [
        # Passed twice, then failed. Only the failing trial has a clean history behind it.
        run(HAIKU, "flaky", passed=True, dollars=1, trial=1),
        run(HAIKU, "flaky", passed=True, dollars=1, trial=2),
        run(HAIKU, "flaky", passed=False, dollars=1, trial=3),
        run(HAIKU, "steady", passed=True, dollars=2, trial=1),
        run(HAIKU, "steady", passed=True, dollars=2, trial=2),
        # One trial is no history at all, however well it went.
        run(HAIKU, "new", passed=True, dollars=3),
    ]
    expensive = [
        run(OPUS, "flaky", passed=True, dollars=10),
        run(OPUS, "steady", passed=True, dollars=20),
        run(OPUS, "new", passed=False, dollars=30),
    ]

    per_task = route_on_history(cheap, expensive)

    # flaky: trials 1 and 2 each see a failure in the others, so Opus serves them for $10 and
    # is right; trial 3 sees two passes, so Haiku serves it for $1 and is wrong.
    assert astuple(per_task["flaky"]) == pytest.approx((21 / 3, 2 / 3, 1 / 3, 2 / 3, 2 / 3))
    # steady: Haiku serves both trials, and Opus is never paid.
    assert astuple(per_task["steady"]) == pytest.approx((2, 1, 0, 0, 0))
    # new: Opus serves it without Haiku being run first, so the cost is Opus's alone.
    assert astuple(per_task["new"]) == pytest.approx((30, 0, 0, 1, 1))


def test_routing_on_fewer_rehearsals_averages_over_which_ones_were_drawn() -> None:
    cheap = [
        run(HAIKU, "flaky", passed=True, dollars=1, trial=1),
        run(HAIKU, "flaky", passed=True, dollars=1, trial=2),
        run(HAIKU, "flaky", passed=False, dollars=1, trial=3),
    ]
    expensive = [run(OPUS, "flaky", passed=True, dollars=10)]

    per_task = route_on_history(cheap, expensive, rehearsals=1)

    # Trials 1 and 2 each have one pass and one fail among the others, so one rehearsal
    # moves the task half the time: cost 0.5 * $1 + 0.5 * $10 = $5.50, always right, and
    # Opus needlessly does it half the time. Trial 3 has two passes behind it, so Haiku
    # always serves it for $1 and is wrong.
    assert astuple(per_task["flaky"]) == pytest.approx((12 / 3, 2 / 3, 1 / 3, 1 / 3, 1 / 3))
    with pytest.raises(ValueError, match="fewer than 3 rehearsals"):
        route_on_history(cheap, expensive, rehearsals=3)


def test_the_saving_interval_pairs_each_task_with_itself() -> None:
    # Tasks cost very different amounts, but the policy is exactly $1 cheaper on every one.
    baseline = {name: Outcome(cost=cost, correct=1) for name, cost in [("a", 5), ("b", 500)]}
    policy = {name: Outcome(cost=outcome.cost - 1, correct=1) for name, outcome in baseline.items()}

    low, high = saving_interval(policy, baseline)

    # Resampling the two sides separately would give an interval hundreds of dollars wide.
    assert (low, high) == pytest.approx((1, 1))


def test_the_saving_interval_spans_zero_when_tasks_disagree_about_the_sign() -> None:
    baseline = {name: Outcome(cost=10, correct=1) for name in "abcd"}
    costs = {"a": 4, "b": 6, "c": 14, "d": 16}
    policy = {name: Outcome(cost=cost, correct=1) for name, cost in costs.items()}

    low, high = saving_interval(policy, baseline)

    assert low < 0 < high
    with pytest.raises(ValueError, match="different tasks"):
        saving_interval({"a": policy["a"]}, baseline)
