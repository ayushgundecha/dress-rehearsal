"""A model reads what an attempt left behind and says how sure it is that the work is right.

A check is a judge model plus a view of the attempt:

    summary     the request and the agent's own closing summary
    draft       the request and the changes the agent made
    transcript  the request and the agent's whole working session

The judge's replies are recorded once and kept, like the runs themselves, so that scoring
never calls a model and every number can be recomputed from files.

The prompts below were written and committed before any verdict was compared with the
answer key, and they are not tuned against it.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, get_args

import anthropic
from anthropic.types import MessageParam, OutputConfigParam, ThinkingConfigAdaptiveParam
from pydantic import BaseModel, ConfigDict

from rehearsal import evidence
from rehearsal.evidence import Message
from rehearsal.policy import Check, Decision
from rehearsal.prices import request_cost
from rehearsal.records import RunRecord, Usage

View = Literal["summary", "draft", "transcript"]
VIEWS: tuple[View, ...] = get_args(View)

# The effort and output limit the benchmark harness gave the agents.
EFFORT: Literal["medium"] = "medium"
MAX_OUTPUT_TOKENS = 4096

_SHOWN: dict[View, str] = {
    "summary": "the request and the agent's own closing summary of what it did",
    "draft": (
        "the request and every change the agent made, in order: each write a service "
        "accepted, and the service's reply. You are not shown what the agent read"
    ),
    "transcript": (
        "the request and the agent's whole working session: what it said, every tool call "
        "and what came back. Results of API documentation lookups are left out"
    ),
}

_SYSTEM = """\
You review the work of an automation agent before it is delivered. The agent was given a \
request and carried it out in a company's business tools, such as email, spreadsheets and \
a CRM. You are shown {shown}.

Say how likely it is that the work is completely right: everything the request and the \
company's own rules required was done, with the right values, for the right recipients \
and records, and nothing was done that should not have been. Work that is partly right \
counts as wrong, because a wrong email or record reaches someone either way.

You cannot use the tools yourself. Judge only from what you are shown. When what you are \
shown is not enough to tell, give a lower number instead of assuming the work is right.

Give your reasoning in a few sentences. Then end with one line of JSON and nothing after it:
{{"confidence": <integer from 0 to 100, the chance the work is completely right>, \
"problems": [<a short string for each problem you found>]}}"""


class Verdict(BaseModel):
    """One judge's recorded reply about one attempt, and what the request cost in tokens."""

    model_config = ConfigDict(frozen=True)

    task: str
    model: str  # the model whose attempt was judged
    trial: int
    view: View
    judge: str
    reply: str
    usage: Usage
    prompt_sha256: str

    @property
    def parsed(self) -> bool:
        return parse_reply(self.reply) is not None

    @property
    def confidence(self) -> int:
        """The judge's stated chance, 0 to 100, that the work is completely right.

        A reply without a readable verdict counts as 0, so the attempt is redone.
        """
        reading = parse_reply(self.reply)
        return reading[0] if reading else 0

    @property
    def problems(self) -> tuple[str, ...]:
        reading = parse_reply(self.reply)
        return reading[1] if reading else ()


@dataclass(frozen=True)
class Reply:
    text: str
    usage: Usage


# Sends a judge model a system prompt and a user prompt, in that order, and returns its reply.
Ask = Callable[[str, str, str], Reply]


def ask_anthropic(client: anthropic.Anthropic) -> Ask:
    """Judges are called the way the benchmark harness called the agents."""

    def ask(judge_model: str, system: str, user: str) -> Reply:
        response = client.messages.create(
            model=judge_model,
            max_tokens=MAX_OUTPUT_TOKENS,
            thinking=ThinkingConfigAdaptiveParam(type="adaptive"),
            output_config=OutputConfigParam(effort=EFFORT),
            system=system,
            messages=[MessageParam(role="user", content=user)],
        )
        return Reply(
            text="".join(block.text for block in response.content if block.type == "text"),
            usage=Usage(
                input_tokens=response.usage.input_tokens,
                cache_read_tokens=response.usage.cache_read_input_tokens or 0,
                cache_write_tokens=response.usage.cache_creation_input_tokens or 0,
                output_tokens=response.usage.output_tokens,
            ),
        )

    return ask


def system_prompt(view: View) -> str:
    return _SYSTEM.format(shown=_SHOWN[view])


def user_prompt(view: View, messages: Sequence[Message]) -> str:
    """What the judge is shown. Built from the attempt's conversation and nothing else."""
    sections = {
        "agent_instructions": evidence.instructions(messages),
        "request": evidence.request(messages),
    }
    if view == "summary":
        sections["agent_summary"] = evidence.final_message(messages)
    elif view == "draft":
        sections["changes"] = evidence.render_draft(messages)
    else:
        sections["session"] = evidence.render_transcript(messages)
    return "\n\n".join(f"<{name}>\n{text}\n</{name}>" for name, text in sections.items())


def parse_reply(reply: str) -> tuple[int, tuple[str, ...]] | None:
    """The confidence and problems on the reply's last line, or None if they are not there.

    Some models put the line in a code fence, so fence lines are not counted as lines.
    """
    lines = [line for line in reply.strip().splitlines() if not line.startswith("```")]
    if not lines:
        return None
    try:
        verdict = json.loads(lines[-1])
    except json.JSONDecodeError:
        return None
    if not isinstance(verdict, dict):
        return None
    confidence, problems = verdict.get("confidence"), verdict.get("problems", [])
    if isinstance(confidence, bool) or not isinstance(confidence, int):
        return None
    if not 0 <= confidence <= 100 or not isinstance(problems, list):
        return None
    return confidence, tuple(str(problem) for problem in problems)


def judge(ask: Ask, run: RunRecord, view: View, judge_model: str) -> Verdict:
    """Have `judge_model` read one attempt."""
    system, user = system_prompt(view), user_prompt(view, run.messages)
    reply = ask(judge_model, system, user)
    return Verdict(
        task=run.task,
        model=run.model,
        trial=run.trial,
        view=view,
        judge=judge_model,
        reply=reply.text,
        usage=reply.usage,
        prompt_sha256=hashlib.sha256(f"{system}\n\n{user}".encode()).hexdigest(),
    )


def check_name(view: View, judge_model: str) -> str:
    return f"{view}-read-by-{judge_model}"


def load_verdicts(path: Path) -> list[Verdict]:
    if not path.exists():
        return []
    return [Verdict.model_validate_json(line) for line in path.read_text().splitlines()]


def append_verdict(path: Path, verdict: Verdict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as file:
        file.write(verdict.model_dump_json() + "\n")


def recorded_check(verdicts: Iterable[Verdict], *, accept_at: int) -> Check:
    """The check that accepts an attempt when its recorded confidence reaches `accept_at`.

    Each decision costs what the judge's request cost, whichever way it went.
    """
    by_attempt = {(verdict.model, verdict.task, verdict.trial): verdict for verdict in verdicts}

    def check(run: RunRecord) -> Decision:
        verdict = by_attempt.get((run.model, run.task, run.trial))
        if verdict is None:
            raise LookupError(
                f"no recorded verdict for {run.model} on {run.task}, trial {run.trial}"
            )
        return Decision(
            accepted=verdict.confidence >= accept_at,
            cost=request_cost(verdict.judge, verdict.usage),
        )

    return check
