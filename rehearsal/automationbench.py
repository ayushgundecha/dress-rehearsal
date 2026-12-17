"""Reads AutomationBench's own output files into run records.

The harness's files are kept as they were written and are the source of truth:

    runs/automationbench/<model>/trial-<n>/export.json     what `auto-bench --export-json` wrote
    runs/automationbench/<model>/trial-<n>/requests.jsonl  what AUTO_BENCH_REQUEST_LOG wrote

The export has each task's conversation, end state and answer-key verdict but only
per-task token totals. The request log has one line per API request, which per-request
pricing needs. The two are joined on the task name and checked against each other.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from automationbench.export import is_aborted

from rehearsal.records import RunRecord, Usage

BENCHMARK = "automationbench"
EXPORT_FILE = "export.json"
REQUEST_LOG_FILE = "requests.jsonl"
_TRIAL_PREFIX = "trial-"


class RecordingMismatch(ValueError):
    """The export and the request log disagree about what a run did."""


def load_trial(trial_dir: Path) -> list[RunRecord]:
    """Read one harness invocation: every task once, with one model."""
    if not trial_dir.name.startswith(_TRIAL_PREFIX):
        raise ValueError(f"expected a directory named {_TRIAL_PREFIX}<n>, got {trial_dir.name!r}")
    trial = int(trial_dir.name.removeprefix(_TRIAL_PREFIX))
    export = json.loads((trial_dir / EXPORT_FILE).read_text())
    model: str = export["meta"]["model"]
    step_cap: int = export["meta"]["max_steps"]
    requests = _requests_by_task(trial_dir / REQUEST_LOG_FILE)

    records = []
    for task in export["tasks"]:
        usage = requests.get(task["name"], ())
        _check_request_log_matches(task, usage)
        records.append(
            RunRecord(
                benchmark=BENCHMARK,
                task=task["name"],
                model=model,
                trial=trial,
                passed=task["passed"],
                score=task["score"],
                aborted=is_aborted(task, step_cap),
                requests=usage,
                messages=tuple(task["messages"]),
                end_state=task["end_state"],
            )
        )
    return records


def load_runs(root: Path) -> list[RunRecord]:
    """Read every recorded trial under `root`, in a stable order.

    A trial is recorded once the harness has written its export, so a trial that is still
    running is left out.
    """
    exports = root.glob(f"*/{_TRIAL_PREFIX}*/{EXPORT_FILE}")
    trial_dirs = sorted(
        (export.parent for export in exports),
        key=lambda trial_dir: (trial_dir.parent.name, int(trial_dir.name.split("-")[-1])),
    )
    return [record for trial_dir in trial_dirs for record in load_trial(trial_dir)]


@dataclass(frozen=True)
class AnswerKey:
    """What the benchmark's hidden assertions said about one attempt.

    Kept apart from `RunRecord` so that nothing which reads an attempt as evidence can
    reach it by accident.
    """

    scored: int
    passed: int
    # The scored assertions that failed, as the harness exported them.
    failed: tuple[dict[str, Any], ...]


def load_answer_keys(trial_dir: Path) -> dict[str, AnswerKey]:
    """Each task's answer-key detail for one trial."""
    export = json.loads((trial_dir / EXPORT_FILE).read_text())
    return {
        task["name"]: AnswerKey(
            scored=task["assertions_total"],
            passed=task["assertions_passed"],
            failed=tuple(
                assertion
                for assertion in task["assertion_results"]
                if not assertion["passed"] and not assertion.get("excluded")
            ),
        )
        for task in export["tasks"]
    }


def _requests_by_task(request_log: Path) -> dict[str, tuple[Usage, ...]]:
    by_task: defaultdict[str, list[tuple[int, Usage]]] = defaultdict(list)
    for line in request_log.read_text().splitlines():
        entry = json.loads(line)
        usage = Usage(
            input_tokens=entry["input_tokens"],
            cache_read_tokens=entry["cached_tokens"],
            cache_write_tokens=entry["cache_write_tokens"],
            output_tokens=entry["output_tokens"],
        )
        by_task[entry["task"]].append((entry["request_index"], usage))
    return {
        task: tuple(usage for _, usage in sorted(entries, key=lambda entry: entry[0]))
        for task, entries in by_task.items()
    }


def _check_request_log_matches(task: dict[str, Any], usage: tuple[Usage, ...]) -> None:
    """Costs are computed from the request log, so it must account for the whole run."""
    name = task["name"]
    if len(usage) != task["num_model_calls"]:
        raise RecordingMismatch(
            f"{name}: the export counts {task['num_model_calls']} model calls "
            f"but the request log has {len(usage)}"
        )
    logged_output = sum(request.output_tokens for request in usage)
    if logged_output != task["output_tokens"]:
        raise RecordingMismatch(
            f"{name}: the export counts {task['output_tokens']} output tokens "
            f"but the request log adds up to {logged_output}"
        )
    logged_prompt = sum(request.prompt_tokens for request in usage)
    if logged_prompt != task["input_tokens"]:
        raise RecordingMismatch(
            f"{name}: the export counts {task['input_tokens']} input tokens "
            f"but the request log adds up to {logged_prompt}"
        )
