"""The price sheet: Anthropic first-party list prices, in USD per million tokens.

Source: https://docs.anthropic.com/en/docs/about-claude/pricing, read on 2026-12-17.

Cache writes use the 5-minute rate, which is the cache the benchmark harness asks for.
Batch, fast mode and data residency prices are left out because no run here uses them.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from rehearsal.records import Usage

_PER_TOKEN = 1 / 1_000_000


@dataclass(frozen=True)
class Rates:
    input: float
    cache_write: float
    cache_read: float
    output: float


@dataclass(frozen=True)
class ModelPrice:
    base: Rates
    # Some models charge more for a request whose prompt is longer than a threshold.
    # The prompt counts every input token: uncached, cache reads and cache writes.
    long_prompt_over: int | None = None
    long_prompt: Rates | None = None

    def rates_for(self, prompt_tokens: int) -> Rates:
        if (
            self.long_prompt is not None
            and self.long_prompt_over is not None
            and prompt_tokens > self.long_prompt_over
        ):
            return self.long_prompt
        return self.base


PRICES: dict[str, ModelPrice] = {
    "claude-opus-5-5": ModelPrice(Rates(input=4.0, cache_write=5.0, cache_read=0.20, output=20.0)),
    "claude-sonnet-5-5": ModelPrice(
        Rates(input=2.0, cache_write=2.50, cache_read=0.10, output=10.0)
    ),
    "claude-haiku-5-5": ModelPrice(
        base=Rates(input=0.10, cache_write=0.125, cache_read=0.01, output=0.50),
        long_prompt_over=100_000,
        long_prompt=Rates(input=0.50, cache_write=0.625, cache_read=0.05, output=2.50),
    ),
}


def price_for(model: str) -> ModelPrice:
    """Look up a model ID, which may carry a date or version suffix after the family name."""
    families = [family for family in PRICES if model == family or model.startswith(family + "-")]
    if not families:
        raise KeyError(f"no price for model {model!r}; add it to rehearsal/prices.py with a source")
    return PRICES[max(families, key=len)]


def request_cost(model: str, usage: Usage) -> float:
    """What one API request cost, in USD."""
    rates = price_for(model).rates_for(usage.prompt_tokens)
    return _PER_TOKEN * (
        usage.input_tokens * rates.input
        + usage.cache_write_tokens * rates.cache_write
        + usage.cache_read_tokens * rates.cache_read
        + usage.output_tokens * rates.output
    )


def run_cost(model: str, requests: Iterable[Usage]) -> float:
    """What a run cost, in USD. Each request is priced on its own, as Anthropic bills it."""
    return sum(request_cost(model, usage) for usage in requests)
