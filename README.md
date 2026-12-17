# Dress Rehearsal

A cheap model can do most of an agent's work if an expensive model redoes what it gets wrong.
That only saves money when something can tell that the cheap model got it wrong.
This project measures what that "something" costs and misses when it has no answer key,
and holds the cheap model's writes as a draft until a check has passed them.

Status: in progress. No results yet.

## Layout

- `rehearsal/` is the Python package: recorded-run schema, price sheet, policy scoring, checks, staging.
- `runs/` will hold the recorded runs every reported number is computed from.
- `site/` will hold the static site that replays them.

## Develop

```sh
uv sync
make check
```

The benchmark harness is [AutomationBench](https://github.com/zapier/AutomationBench),
pinned in `pyproject.toml` to the commit this was built against.
