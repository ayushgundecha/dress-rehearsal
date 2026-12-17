"""The data the site shows: the two tables and the replayed attempts.

The site computes nothing about the models. Every number it shows is written here, from
the recordings, so it can be traced to a file.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict
from typing import Any

from rehearsal import evidence
from rehearsal.automationbench import AnswerKey
from rehearsal.judge import Verdict
from rehearsal.policy import route_on_history, single_model, summarize
from rehearsal.prices import request_cost, run_cost
from rehearsal.records import RunRecord
from rehearsal.report import (
    Row,
    ceiling,
    comparison,
    judged_attempts,
    ranking_skill,
    rehearsal_curve,
    sweep,
)


def site_data(
    cheap: Sequence[RunRecord],
    expensive: Sequence[RunRecord],
    verdicts_by_check: Mapping[str, Sequence[Verdict]],
    *,
    answer_keys: Callable[[RunRecord], AnswerKey],
    scenes: Sequence[tuple[str, int]],
    accept_at: int,
) -> dict[str, Any]:
    attempts = judged_attempts(cheap, verdicts_by_check)
    by_attempt = {(run.task, run.trial): run for run in cheap}
    principal = single_model(expensive)
    curve = rehearsal_curve(cheap, expensive)
    # For each number of rehearsals, how often each task's takes go to the cheap model.
    handed = {asked: route_on_history(cheap, expensive, rehearsals=asked) for asked in curve}
    return {
        "cheap": _model(cheap),
        "expensive": _model(expensive),
        "acceptAt": accept_at,
        "judgedAttempts": len(attempts),
        "comparison": [
            _row(row)
            for row in comparison(cheap, expensive, verdicts_by_check, accept_at=accept_at)
        ],
        # The two below are scored on every recorded attempt, not only the judged ones.
        "ceiling": _row(ceiling(cheap, expensive)),
        "rehearsalCurve": [_row(row) | {"rehearsals": asked} for asked, row in curve.items()],
        "checks": [
            {
                "check": check,
                "view": verdicts[0].view,
                "judge": verdicts[0].judge,
                "rankingSkill": ranking_skill(attempts, verdicts),
                # USD per attempt read.
                "readCost": sum(request_cost(v.judge, v.usage) for v in verdicts) / len(verdicts),
                "unreadable": sum(not verdict.parsed for verdict in verdicts),
                "sweep": [
                    {"acceptAt": accept_at, "saved": summarize(principal).cost - outcome.cost}
                    | _camel(asdict(outcome))
                    for accept_at, outcome in sweep(attempts, expensive, verdicts).items()
                ],
            }
            for check, verdicts in verdicts_by_check.items()
        ],
        # Each task's recorded trials in order, for the rehearsal sheet.
        "tasks": [
            {
                "task": task,
                "cheap": [run.passed for run in cheap if run.task == task and not run.aborted],
                "expensive": [
                    run.passed for run in expensive if run.task == task and not run.aborted
                ],
                # Indexed by rehearsals asked for, starting at one.
                "handed": [1 - per_task[task].fallbacks for per_task in handed.values()],
            }
            for task in sorted(principal)
        ],
        "scenes": [
            _scene(
                by_attempt[scene],
                answer_keys(by_attempt[scene]),
                verdicts_by_check,
                expensive,
                accept_at,
            )
            for scene in scenes
        ],
    }


def _model(runs: Sequence[RunRecord]) -> dict[str, Any]:
    completed = [run for run in runs if not run.aborted]
    return {
        "model": runs[0].model,
        "runs": len(completed),
        "passed": sum(run.passed for run in completed),
        "tasks": len({run.task for run in completed}),
        "trials": len({run.trial for run in completed}),
    }


def _row(row: Row) -> dict[str, Any]:
    return {
        "key": row.key,
        "saved": row.saved,
        "savedLow": row.saved_low,
        "savedHigh": row.saved_high,
    } | _camel(asdict(row.outcome))


def _scene(
    run: RunRecord,
    key: AnswerKey,
    verdicts_by_check: Mapping[str, Sequence[Verdict]],
    expensive: Sequence[RunRecord],
    accept_at: int,
) -> dict[str, Any]:
    redo = [other for other in expensive if other.task == run.task and not other.aborted]
    return {
        "task": run.task,
        "trial": run.trial,
        "request": evidence.request(run.messages),
        "understudy": {
            "model": run.model,
            "cost": run_cost(run.model, run.requests),
            "toolCalls": len(evidence.tool_calls(run.messages)),
            "summary": evidence.final_message(run.messages),
            "changes": [
                {
                    "method": str(write.arguments.get("method", "")).upper(),
                    "url": str(write.arguments.get("url", "")),
                    "body": evidence.readable_body(write),
                }
                for write in evidence.staged_writes(run.messages)
            ],
        },
        "conductors": [
            {
                "check": check,
                "view": verdict.view,
                "judge": verdict.judge,
                "confidence": verdict.confidence,
                "accepted": verdict.confidence >= accept_at,
                "cost": request_cost(verdict.judge, verdict.usage),
                "problems": list(verdict.problems),
                "reply": verdict.reply,
            }
            for check, verdicts in verdicts_by_check.items()
            for verdict in verdicts
            if (verdict.model, verdict.task, verdict.trial) == (run.model, run.task, run.trial)
        ],
        "answerKey": {
            "passed": run.passed,
            "scored": key.scored,
            "scoredPassed": key.passed,
            "failed": [
                {"type": assertion["type"], "params": assertion.get("params", {})}
                for assertion in key.failed
            ],
        },
        "principal": {
            "model": redo[0].model,
            "runs": len(redo),
            "passed": sum(other.passed for other in redo),
            "meanCost": sum(run_cost(other.model, other.requests) for other in redo) / len(redo),
        },
    }


def _camel(fields: Mapping[str, Any]) -> dict[str, Any]:
    def camel(name: str) -> str:
        head, *rest = name.split("_")
        return head + "".join(part.title() for part in rest)

    return {camel(name): value for name, value in fields.items()}
