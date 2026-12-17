"""Command line entry point: `rehearsal <command>`."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from rehearsal.automationbench import BENCHMARK, EXPORT_FILE, REQUEST_LOG_FILE, load_trial

# The scored AutomationBench domains. `simple` is a 200-task warm-up set outside the score.
PUBLIC_DOMAINS = ("sales", "marketing", "operations", "support", "finance", "hr")


def record(args: argparse.Namespace) -> int:
    """Run the unmodified harness once over the tasks and keep the files it writes."""
    trial_dir: Path = args.runs / BENCHMARK / args.model / f"trial-{args.trial}"
    export = trial_dir / EXPORT_FILE
    if export.exists():
        print(f"{export} already exists; recordings are never overwritten", file=sys.stderr)
        return 1
    trial_dir.mkdir(parents=True, exist_ok=True)

    command = [
        str(Path(sys.executable).with_name("auto-bench")),
        *("--model", args.model),
        *("--domains", args.domains),
        *("--export-json", str(export)),
        # The harness would otherwise re-run cut-off tasks and merge them in, which leaves
        # the request log describing attempts the export no longer contains.
        "--no-ensure-complete",
        *args.harness_args,
    ]
    if args.tasks:
        command += ["--tasks", args.tasks]
    if args.effort:
        command += ["--reasoning-effort", args.effort]
    environment = os.environ | {"AUTO_BENCH_REQUEST_LOG": str(trial_dir / REQUEST_LOG_FILE)}
    completed = subprocess.run(command, env=environment, check=False)
    if completed.returncode != 0:
        return completed.returncode

    records = load_trial(trial_dir)
    passed = sum(record.passed for record in records)
    aborted = sum(record.aborted for record in records)
    print(f"recorded {len(records)} runs in {trial_dir}: {passed} passed, {aborted} aborted")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="rehearsal", description=__doc__)
    commands = parser.add_subparsers(required=True)

    record_parser = commands.add_parser(
        "record",
        help="record one trial of a model on AutomationBench",
        epilog="Arguments after `--` are passed to the harness unchanged.",
    )
    record_parser.add_argument("--model", required=True)
    record_parser.add_argument("--trial", type=int, required=True)
    record_parser.add_argument("--runs", type=Path, default=Path("runs"))
    record_parser.add_argument("--domains", default=",".join(PUBLIC_DOMAINS))
    record_parser.add_argument("--tasks", help="comma-separated task names; default is all")
    record_parser.add_argument("--effort", help="reasoning effort, as the harness names it")
    record_parser.add_argument("harness_args", nargs="*")
    record_parser.set_defaults(run=record)

    args = parser.parse_args()
    return int(args.run(args))


if __name__ == "__main__":
    sys.exit(main())
