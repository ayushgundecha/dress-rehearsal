"""Command line entry point: `rehearsal <command>`."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

from rehearsal.automationbench import (
    BENCHMARK,
    EXPORT_FILE,
    REQUEST_LOG_FILE,
    load_runs,
    load_trial,
)
from rehearsal.judge import (
    VIEWS,
    append_verdict,
    ask_anthropic,
    check_name,
    judge,
    load_verdicts,
    recorded_check,
)
from rehearsal.policy import (
    answer_key,
    cascade,
    no_check,
    route_on_history,
    saving_interval,
    single_model,
    summarize,
)
from rehearsal.prices import request_cost

# The scored AutomationBench domains. `simple` is a 200-task warm-up set outside the score.
PUBLIC_DOMAINS = ("sales", "marketing", "operations", "support", "finance", "hr")
# The pinned harness predates Haiku 5.5 and would give it a fixed thinking budget where the
# other 5.5 models get adaptive thinking. This puts every model on the same request shape.
ADAPTIVE_MODELS = "haiku-5-5"
# A judge's "more likely right than wrong". Fixed before any verdict was scored.
ACCEPT_AT = 50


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
        *("--reasoning-effort", args.effort),
        *("--max-concurrent", str(args.max_concurrent)),
        # The harness would otherwise re-run cut-off tasks and merge them in, which leaves
        # the request log describing attempts the export no longer contains.
        "--no-ensure-complete",
        *args.harness_args,
    ]
    if args.tasks:
        command += ["--tasks", args.tasks]
    environment = os.environ | {
        "AUTO_BENCH_REQUEST_LOG": str(trial_dir / REQUEST_LOG_FILE),
        "AUTO_BENCH_ADAPTIVE_MODELS": ADAPTIVE_MODELS,
    }
    completed = subprocess.run(command, env=environment, check=False)
    if completed.returncode != 0:
        return completed.returncode

    records = load_trial(trial_dir)
    passed = sum(record.passed for record in records)
    aborted = sum(record.aborted for record in records)
    print(f"recorded {len(records)} runs in {trial_dir}: {passed} passed, {aborted} aborted")
    return 0


def check(args: argparse.Namespace) -> int:
    """Have a judge model read every recorded attempt by one model, and keep its verdicts."""
    path: Path = args.checks / BENCHMARK / f"{check_name(args.view, args.judge)}.jsonl"
    judged = {(verdict.task, verdict.trial) for verdict in load_verdicts(path)}
    attempts = [
        run
        for run in load_runs(args.runs / BENCHMARK)
        if run.model == args.model and not run.aborted and (run.task, run.trial) not in judged
    ][: args.limit]

    ask = ask_anthropic(anthropic.Anthropic())
    spent = 0.0
    with ThreadPoolExecutor(max_workers=args.max_concurrent) as pool:
        verdicts = pool.map(lambda run: judge(ask, run, args.view, args.judge), attempts)
        # Verdicts are written as they arrive, so an interrupted run resumes where it stopped.
        for verdict in verdicts:
            append_verdict(path, verdict)
            spent += request_cost(verdict.judge, verdict.usage)
    print(f"recorded {len(attempts)} verdicts in {path} for ${spent:.2f}")
    return 0


def score(args: argparse.Namespace) -> int:
    """Print what each way of serving the recorded tasks costs and delivers."""
    runs = load_runs(args.runs / BENCHMARK)
    cheap = [run for run in runs if run.model == args.cheap]
    expensive = [run for run in runs if run.model == args.expensive]
    rows = {
        f"{args.expensive} does every task": single_model(expensive),
        f"{args.cheap} first, answer key decides": cascade(cheap, expensive, answer_key),
        f"{args.cheap} first, no check": cascade(cheap, expensive, no_check),
    }
    rows[f"{args.cheap} only on tasks it passed in every other trial"] = route_on_history(
        cheap, expensive
    )
    for path in sorted((args.checks / BENCHMARK).glob("*.jsonl")):
        verdicts = [verdict for verdict in load_verdicts(path) if verdict.model == args.cheap]
        rows[f"{args.cheap} first, {path.stem} decides"] = cascade(
            cheap, expensive, recorded_check(verdicts, accept_at=args.accept_at)
        )

    for model, model_runs in ((args.cheap, cheap), (args.expensive, expensive)):
        aborted = sum(run.aborted for run in model_runs)
        tasks = len({run.task for run in model_runs})
        print(f"{model}: {len(model_runs)} runs of {tasks} tasks, {aborted} cut short and left out")
    print()
    baseline = single_model(expensive)
    width = max(len(name) for name in rows)
    saved_heading = f"saved vs {args.expensive} (95% interval)"
    print(
        f"{'':{width}}  {'$ per 1,000 tasks':>17}  {saved_heading:>44}"
        f"  {'correct':>7}  {'wrong work shipped':>18}  {'needless redos':>14}"
    )
    for name, per_task in rows.items():
        outcome = summarize(per_task)
        low, high = saving_interval(per_task, baseline)
        saved = 1000 * (summarize(baseline).cost - outcome.cost)
        saving = f"{saved:,.0f} ({1000 * low:,.0f} to {1000 * high:,.0f})"
        print(
            f"{name:{width}}  {1000 * outcome.cost:>17,.0f}  {saving:>44}  {outcome.correct:>7.1%}"
            f"  {outcome.shipped_errors:>18.1%}  {outcome.needless_redos:>14.1%}"
        )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="rehearsal", description=__doc__)
    commands = parser.add_subparsers(required=True)

    score_parser = commands.add_parser("score", help="score the recorded AutomationBench runs")
    score_parser.add_argument("--cheap", default="claude-haiku-5-5")
    score_parser.add_argument("--expensive", default="claude-opus-5-5")
    score_parser.add_argument("--runs", type=Path, default=Path("runs"))
    score_parser.add_argument("--checks", type=Path, default=Path("checks"))
    score_parser.add_argument(
        "--accept-at",
        type=int,
        default=ACCEPT_AT,
        help="a judge's work ships when its confidence, 0 to 100, reaches this",
    )
    score_parser.set_defaults(run=score)

    check_parser = commands.add_parser(
        "check", help="have a judge model read every recorded attempt by one model"
    )
    check_parser.add_argument("--view", choices=VIEWS, required=True)
    check_parser.add_argument("--judge", required=True, help="the model that reads the attempts")
    check_parser.add_argument("--model", default="claude-haiku-5-5", help="whose attempts to read")
    check_parser.add_argument("--runs", type=Path, default=Path("runs"))
    check_parser.add_argument("--checks", type=Path, default=Path("checks"))
    check_parser.add_argument("--limit", type=int, help="read at most this many attempts")
    check_parser.add_argument("--max-concurrent", type=int, default=6)
    check_parser.set_defaults(run=check)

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
    record_parser.add_argument(
        "--effort",
        default="medium",
        help="reasoning effort; medium is Anthropic's default on Opus 5.5 and Haiku 5.5",
    )
    record_parser.add_argument("--max-concurrent", type=int, default=6)
    record_parser.add_argument("harness_args", nargs="*")
    record_parser.set_defaults(run=record)

    args = parser.parse_args()
    return int(args.run(args))


if __name__ == "__main__":
    sys.exit(main())
