# Dress Rehearsal

**Live site: [dressrehearsal.vercel.app](https://dressrehearsal.vercel.app/)**

A cheap model can do most of an agent's work if an expensive model redoes what it gets
wrong. That only saves money when something can tell which attempts were wrong.

Orchestra's [The Best Way to Shortlist Models](https://orchestradotai.substack.com/p/the-best-way-to-shortlist-models)
prices models this way, with Opus redoing every failure, and adds in a footnote that "a
fallback only works when you can tell." This project measures what telling costs when
nothing hands you the answer key.

![The stage replays one recorded attempt: the reviewer gives wrong work 83 out of 100](docs/stage.jpg)

## What it found

Haiku 5.5 is the cheap model and Opus 5.5 the expensive one, on the 30 public tasks of
Zapier's [AutomationBench](https://github.com/zapier/AutomationBench). Opus alone costs $426
per 1,000 tasks and gets 91.1% of them right. Haiku alone costs $17 and gets 31% right.

**Reviewing each attempt afterwards does not pay.** A second model reads Haiku's attempt and
gives a confidence from 0 to 100. Work at 50 or above ships, and Opus redoes the rest.

| Who reviews | $ per 1,000 tasks | Saved vs Opus alone (95% interval) | Right | Wrong work shipped |
| --- | ---: | ---: | ---: | ---: |
| Opus reads the whole session | 367 | 59 (11 to 106) | 73.3% | 21.1% |
| Haiku reads the whole session | 315 | 111 (59 to 166) | 77.8% | 15.6% |
| Opus reads only the changes made | 430 | -4 (-30 to 25) | 87.0% | 4.4% |
| Haiku reads only the changes made | 439 | -13 (-19 to -3) | 90.4% | 1.1% |
| Haiku reads only the agent's summary | 444 | -18 (-19 to -16) | 91.1% | 0% |

No reviewer at any bar from 0 to 100 is both cheaper than Opus alone and as accurate. The
best one, Opus reading the whole session, ranks a right attempt above a wrong one 77% of
the time and costs $103 per 1,000 attempts just to run.

![Five reviewers at every bar: wrong work shipped against money saved](docs/conductors.jpg)

**Deciding beforehand does, modestly.** Grade a few run-throughs of each task first, and
give Haiku only the tasks it passed every time. Nothing is checked while serving.

| Clean rehearsals asked for | $ per 1,000 tasks | Saved vs Opus alone (95% interval) | Right | Wrong work shipped |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 301 | 125 (79 to 173) | 79.7% | 13.0% |
| 2 | 354 | 72 (34 to 115) | 87.2% | 4.9% |
| 3 | 375 | 51 (18 to 89) | 89.4% | 2.5% |
| 5 | 393 | 33 (8 to 65) | 90.4% | 1.3% |
| 9 | 411 | 15 (1 to 39) | 90.2% | 1.0% |
| Ceiling: an answer key decides every attempt | 313 | 113 (66 to 163) | 92.7% | 0% |

Three rehearsals save about what the best reviewer saves ($51 against $59) and ship a
ninth of the wrong work (2.5% against 21.1%). The saving is small: 12% of the Opus bill,
and under half of what an answer key would allow.

![The rehearsal sheet: ten takes of each task and what the gate decides](docs/rehearsals.jpg)

## What this does not show

- **Thirty tasks from one benchmark is a small sample.** The intervals are wide.
- **The benchmark repeats the identical task.** Production sees varying requests of one
  kind, so a clean rehearsal says less there than it does here.
- **The rehearsals are graded by the benchmark's answer key.** In production the grader is
  an eval somebody wrote or generated, and it can be wrong too.
- **Each reviewer is one prompt design, not tuned.** A better one may exist. Ten of Haiku's
  90 session readings ran out of output room and count as a rejection.
- **Opus was recorded three times a task**, so its cost and pass rate per task are rough.
- **The two tables use different samples.** Reviewers are scored on the 90 attempts they
  read (three per task), and the rehearsal gate on all 300.

## How the numbers are made

Every number comes from recorded files in this repository. Scoring never calls a model.

1. **Record.** `rehearsal record` runs the unmodified AutomationBench harness, pinned to
   commit `e1d85be`, and keeps what it writes under `runs/`. Haiku 5.5 did each task ten
   times and Opus 5.5 three times, at medium effort: 390 runs, none cut short.
2. **Price.** Each API request is priced from the harness's request log at Anthropic's list
   prices on 17 December 2026, cache reads and writes included.
3. **Review.** `rehearsal check` has a judge model read each Haiku attempt and keeps its
   reply under `checks/`. A reviewer sees the request plus one view of the attempt: the
   agent's summary, the changes it made, or the whole session. The prompts and the bar of
   50 were committed before any verdict was compared with the answer key, and a test
   confirms no reviewer is shown the benchmark's assertions or score.
4. **Score.** `rehearsal score` prints both tables. A redone task costs what Opus spent on
   that task, as in Orchestra's post, and is right as often as Opus was on it. Tasks weigh
   equally, and intervals come from resampling whole tasks.
5. **Show.** `rehearsal export` writes the site's data file. The site computes nothing
   about the models.

## Recompute it

You need [uv](https://docs.astral.sh/uv/). No API key is needed to score.

```sh
uv sync
uv run rehearsal score
make check        # ruff, mypy and the tests
```

To run the site locally you need Node and pnpm:

```sh
make site-data    # rewrites site/src/data/recordings.json from the recordings
pnpm --dir site install
pnpm --dir site dev
```

Recording again needs `ANTHROPIC_API_KEY` and costs money. One Haiku trial of the 30 tasks
was about $0.50 and one Opus trial about $12.80. The five reviewers cost $12.61 in total,
$9.28 of it for Opus reading whole sessions.

```sh
uv run rehearsal record --model claude-haiku-5-5 --trial 11
uv run rehearsal check --view transcript --judge claude-opus-5-5
```

## Layout

| Path | What it holds |
| --- | --- |
| `rehearsal/records.py` | The shape of one recorded run |
| `rehearsal/automationbench.py` | Reads the harness's files and checks them against each other |
| `rehearsal/prices.py` | The price sheet, with its source |
| `rehearsal/evidence.py` | What a reviewer may read about an attempt |
| `rehearsal/judge.py` | The reviewer prompts and recorded verdicts |
| `rehearsal/policy.py` | Scores a fallback, or a rehearsal gate, from recordings |
| `rehearsal/report.py` | The two tables |
| `rehearsal/site.py` | The site's data export |
| `runs/` | Every recorded run |
| `checks/` | Every reviewer's reply |
| `site/` | The static site, React and TypeScript |
| `tests/` | Tests whose expected values are worked out by hand |

## Credits

The tasks, the simulated business tools and the answer key are Zapier's
[AutomationBench](https://github.com/zapier/AutomationBench), used under its MIT licence.
The recorded runs under `runs/` contain its task text. The question comes from
[Orchestra](https://orchestra.ai/)'s writing on cost per finished task.

Built by [Ayush Gundecha](https://ayushgundecha.dev/). Released under the MIT licence.
