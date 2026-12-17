"""Expected costs here are worked out by hand from Anthropic's pricing page, not from the code."""

import pytest

from rehearsal.prices import price_for, request_cost, run_cost
from rehearsal.records import Usage


def test_opus_matches_anthropics_worked_example() -> None:
    # The pricing page's own example: 10,000 uncached input, 40,000 cache reads and
    # 15,000 output tokens on Opus 5.5 come to $0.04 + $0.008 + $0.30.
    usage = Usage(input_tokens=10_000, cache_read_tokens=40_000, output_tokens=15_000)
    assert request_cost("claude-opus-5-5", usage) == pytest.approx(0.348)


def test_haiku_under_the_long_prompt_threshold() -> None:
    # Prompt is 20,000 + 70,000 + 5,000 = 95,000 tokens, so base rates apply:
    # 20,000 x $0.10 + 5,000 x $0.125 + 70,000 x $0.01 + 1,000 x $0.50, per million.
    usage = Usage(
        input_tokens=20_000, cache_read_tokens=70_000, cache_write_tokens=5_000, output_tokens=1_000
    )
    assert request_cost("claude-haiku-5-5", usage) == pytest.approx(0.003825)


def test_haiku_over_the_threshold_pays_long_prompt_rates_on_every_token() -> None:
    # Prompt is 20,000 + 80,000 + 5,000 = 105,000 tokens, so every rate is 5x:
    # 20,000 x $0.50 + 5,000 x $0.625 + 80,000 x $0.05 + 1,000 x $2.50, per million.
    usage = Usage(
        input_tokens=20_000, cache_read_tokens=80_000, cache_write_tokens=5_000, output_tokens=1_000
    )
    assert request_cost("claude-haiku-5-5", usage) == pytest.approx(0.019625)


def test_haiku_threshold_is_exclusive() -> None:
    # "Up to 100,000 tokens" is the base price; one token more is the long-prompt price.
    at = Usage(input_tokens=100_000, output_tokens=0)
    over = Usage(input_tokens=100_001, output_tokens=0)
    assert request_cost("claude-haiku-5-5", at) == pytest.approx(0.01)
    assert request_cost("claude-haiku-5-5", over) == pytest.approx(0.0500005)


def test_requests_are_priced_one_at_a_time() -> None:
    # Two 60,000-token prompts total 120,000 tokens but neither passes the threshold,
    # so both pay base rates: 2 x 60,000 x $0.10 per million.
    requests = [Usage(input_tokens=60_000, output_tokens=0)] * 2
    assert run_cost("claude-haiku-5-5", requests) == pytest.approx(0.012)


def test_opus_has_no_long_prompt_price() -> None:
    usage = Usage(input_tokens=900_000, output_tokens=0)
    assert request_cost("claude-opus-5-5", usage) == pytest.approx(3.6)


def test_model_ids_with_a_date_suffix_resolve_to_their_family() -> None:
    assert price_for("claude-haiku-5-5-20261001") is price_for("claude-haiku-5-5")


def test_an_unknown_model_is_an_error_not_a_guess() -> None:
    with pytest.raises(KeyError):
        price_for("claude-haiku-5")
