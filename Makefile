.PHONY: check fmt test site-data site-check

check:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy
	uv run pytest -q

fmt:
	uv run ruff check --fix .
	uv run ruff format .

test:
	uv run pytest -q

# The attempts the site replays, one for each way a check can be right or wrong.
SCENES = finance.budget_reallocation:2 finance.budget_reallocation:1 \
	finance.xero_bill_cap_v2:3 sales.docusign_void_and_resend:1

site-data:
	uv run rehearsal export --out site/src/data/recordings.json $(foreach scene,$(SCENES),--scene $(scene))

site-check:
	pnpm --dir site typecheck
	pnpm --dir site build
