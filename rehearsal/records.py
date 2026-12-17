"""The shape of a recorded run. Every number the project reports is computed from these."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class Usage(BaseModel):
    """Token counts for one API request, as the provider billed them."""

    model_config = ConfigDict(frozen=True)

    input_tokens: int  # uncached input only
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    output_tokens: int

    @property
    def prompt_tokens(self) -> int:
        """Everything the request sent in, which is what long-prompt pricing is judged on."""
        return self.input_tokens + self.cache_read_tokens + self.cache_write_tokens


class RunRecord(BaseModel):
    """One model's attempt at one task, as the benchmark harness recorded it."""

    model_config = ConfigDict(frozen=True)

    benchmark: str
    task: str
    model: str
    trial: int
    # The benchmark's answer key: every scored assertion passed.
    passed: bool
    # The fraction of scored assertions that passed.
    score: float
    # Infrastructure cut the run short, so `passed` says nothing about the model.
    aborted: bool
    requests: tuple[Usage, ...]
    messages: tuple[dict[str, Any], ...]
    end_state: dict[str, Any]
