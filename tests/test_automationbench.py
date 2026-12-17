import json
from pathlib import Path
from typing import Any

import pytest

from rehearsal.automationbench import RecordingMismatch, load_runs, load_trial
from rehearsal.records import Usage

FIXTURES = Path(__file__).parent / "fixtures" / "automationbench"


def exported_task(name: str, **overrides: Any) -> dict[str, Any]:
    """The fields of an exported task that the reader uses, for a run of one request."""
    task: dict[str, Any] = {
        "name": name,
        "passed": True,
        "score": 1.0,
        "steps": 1,
        "num_model_calls": 1,
        "input_tokens": 1000,
        "output_tokens": 5,
        "messages": [{"role": "assistant", "content": "Done."}],
        "end_state": {},
    }
    return task | overrides


def logged_request(task: str, index: int = 1, **tokens: int) -> dict[str, Any]:
    counts = {"input_tokens": 1000, "cached_tokens": 0, "cache_write_tokens": 0, "output_tokens": 5}
    return {"task": task, "request_index": index} | counts | tokens


def write_trial(
    root: Path,
    tasks: list[dict[str, Any]],
    log: list[dict[str, Any]],
    model: str = "claude-haiku-5-5",
    trial: int = 1,
) -> Path:
    trial_dir = root / model / f"trial-{trial}"
    trial_dir.mkdir(parents=True)
    export = {"meta": {"model": model, "max_steps": 50}, "tasks": tasks}
    (trial_dir / "export.json").write_text(json.dumps(export))
    (trial_dir / "requests.jsonl").write_text("".join(json.dumps(line) + "\n" for line in log))
    return trial_dir


def test_reads_what_the_real_harness_wrote() -> None:
    [record] = load_trial(FIXTURES / "stub-model" / "trial-1")

    assert record.benchmark == "automationbench"
    assert record.task == "hr.learning_compliance_report"
    assert record.model == "stub-model"
    assert record.trial == 1
    # The stand-in model did nothing, and a task that needs work must not pass for free.
    assert record.passed is False
    assert record.score == 0.0
    assert record.aborted is False
    assert record.requests == (Usage(input_tokens=1000, output_tokens=5),)
    assert [message["role"] for message in record.messages] == ["system", "user", "assistant"]
    assert "gmail" in record.end_state


def test_each_task_gets_its_own_requests_in_the_order_they_were_made(tmp_path: Path) -> None:
    # Tasks run concurrently, so their log lines interleave and can land out of order.
    tasks = [
        exported_task("a", num_model_calls=2, input_tokens=300, output_tokens=30),
        exported_task("b", input_tokens=700, output_tokens=7),
    ]
    log = [
        logged_request("a", index=2, input_tokens=200, output_tokens=20),
        logged_request("b", index=1, input_tokens=700, output_tokens=7),
        logged_request("a", index=1, input_tokens=100, output_tokens=10),
    ]

    a, b = load_trial(write_trial(tmp_path, tasks, log))

    assert a.requests == (
        Usage(input_tokens=100, output_tokens=10),
        Usage(input_tokens=200, output_tokens=20),
    )
    assert b.requests == (Usage(input_tokens=700, output_tokens=7),)


def test_cached_tokens_are_kept_apart_from_uncached_input(tmp_path: Path) -> None:
    # The export's input total counts cache reads and writes; the request log splits them.
    tasks = [exported_task("a", input_tokens=1050)]
    log = [logged_request("a", input_tokens=100, cached_tokens=900, cache_write_tokens=50)]

    [record] = load_trial(write_trial(tmp_path, tasks, log))

    assert record.requests == (
        Usage(input_tokens=100, cache_read_tokens=900, cache_write_tokens=50, output_tokens=5),
    )


@pytest.mark.parametrize(
    ("task", "log"),
    [
        pytest.param(exported_task("a", num_model_calls=2), [logged_request("a")], id="request"),
        pytest.param(exported_task("a"), [], id="every request"),
        pytest.param(exported_task("a", output_tokens=6), [logged_request("a")], id="output"),
        pytest.param(exported_task("a", input_tokens=1001), [logged_request("a")], id="input"),
    ],
)
def test_a_request_log_that_misses_part_of_a_run_is_refused(
    tmp_path: Path, task: dict[str, Any], log: list[dict[str, Any]]
) -> None:
    with pytest.raises(RecordingMismatch):
        load_trial(write_trial(tmp_path, [task], log))


def test_a_run_cut_off_before_its_tool_calls_ran_is_marked_aborted(tmp_path: Path) -> None:
    pending_call = {"role": "assistant", "content": "", "tool_calls": [{"id": "1"}]}
    tasks = [
        exported_task("cut_off", passed=False, score=0.0, steps=3, messages=[pending_call]),
        # The same transcript at the step cap is the model running out of turns, not an abort.
        exported_task("out_of_turns", passed=False, score=0.0, steps=50, messages=[pending_call]),
    ]
    log = [logged_request("cut_off"), logged_request("out_of_turns")]

    cut_off, out_of_turns = load_trial(write_trial(tmp_path, tasks, log))

    assert cut_off.aborted is True
    assert out_of_turns.aborted is False


def test_loads_every_model_and_trial_under_a_root(tmp_path: Path) -> None:
    for model, trial in [("claude-opus-5-5", 2), ("claude-haiku-5-5", 1), ("claude-opus-5-5", 1)]:
        write_trial(tmp_path, [exported_task("a")], [logged_request("a")], model=model, trial=trial)

    records = load_runs(tmp_path)

    assert [(record.model, record.trial) for record in records] == [
        ("claude-haiku-5-5", 1),
        ("claude-opus-5-5", 1),
        ("claude-opus-5-5", 2),
    ]
