// The sheet under the stage: what the current beat left on the record, and the running bill.

import { useState, type ReactNode } from "react";

import type { SceneNotes } from "../content/scenes";
import { recordings, type Conductor } from "../data";
import { modelName, usd } from "../format";
import { conductorLabel, type Play } from "./beats";
import { describeAssertion, describeChange } from "./describe";

function Clamp({ children, resetKey }: { children: ReactNode; resetKey: string }) {
  const [open, setOpen] = useState<string | null>(null);
  const isOpen = open === resetKey;
  return (
    <div className={`clamp${isOpen ? " clamp-open" : ""}`}>
      <div className="clamp-body">{children}</div>
      <button className="text-button" onClick={() => setOpen(isOpen ? null : resetKey)}>
        {isOpen ? "Show less" : "Read all of it"}
      </button>
    </div>
  );
}

function Meter({ conductor, lead = false }: { conductor: Conductor; lead?: boolean }) {
  return (
    <div className={`meter${lead ? " meter-lead" : ""}`}>
      <span className="meter-label">{conductorLabel(conductor)}</span>
      <span className="meter-track" aria-hidden="true">
        <span className="meter-fill" style={{ width: `${conductor.confidence}%` }} />
        <span className="meter-bar" style={{ left: `${recordings.acceptAt}%` }} />
      </span>
      <span className="meter-value">{conductor.confidence}</span>
      <span className={`meter-call ${conductor.accepted ? "call-on" : "call-stop"}`}>
        {conductor.accepted ? "plays on" : "stop"}
      </span>
    </div>
  );
}

function plain(markdown: string): string {
  return markdown.replace(/\*\*/g, "");
}

/** A judge's reply without the machine-readable verdict line it ends on. */
function reasoning(reply: string): string {
  const lines = reply
    .trim()
    .split("\n")
    .filter((line) => !line.startsWith("```"));
  if (lines.at(-1)?.startsWith("{")) lines.pop();
  return plain(lines.join("\n").trim());
}

function Detail({ play, beatIndex, notes }: Props) {
  const { scene, lead, others } = play;
  const id = play.beats[beatIndex]!.id;
  const resetKey = `${scene.task}:${scene.trial}:${id}`;

  switch (id) {
    case "request":
      return (
        <>
          <h3>The request</h3>
          <Clamp resetKey={resetKey}>
            <p className="quote">{scene.request}</p>
          </Clamp>
        </>
      );
    case "take":
      return (
        <>
          <h3>
            What the understudy changed{" "}
            <span className="aside">
              {scene.understudy.changes.length} writes out of {scene.understudy.toolCalls} tool calls
            </span>
          </h3>
          <ol className="changes">
            {scene.understudy.changes.map((change, index) => {
              const { service, what } = describeChange(change);
              return (
                <li key={index}>
                  <span className="service">{service}</span>
                  <span>{what}</span>
                </li>
              );
            })}
          </ol>
        </>
      );
    case "bow":
      return (
        <>
          <h3>The understudy's own summary</h3>
          <Clamp resetKey={resetKey}>
            <p className="quote pre">{plain(scene.understudy.summary)}</p>
          </Clamp>
        </>
      );
    case "verdict":
      return (
        <>
          <h3>
            The conductor's verdict{" "}
            <span className="aside">
              work goes on at {recordings.acceptAt} or above, and reading it cost {usd(lead.cost)}
            </span>
          </h3>
          <Meter conductor={lead} lead />
          <Clamp resetKey={resetKey}>
            <p className="quote pre">{reasoning(lead.reply)}</p>
          </Clamp>
          <p className="note">Four cheaper conductors heard the same take:</p>
          {others.map((conductor) => (
            <Meter key={conductor.check} conductor={conductor} />
          ))}
        </>
      );
    case "cue":
      return lead.accepted ? (
        <>
          <h3>The curtain goes up</h3>
          <p className="body">
            The understudy's {scene.understudy.changes.length} changes take effect and the customer
            gets its work. The principal is never called, so the take cost{" "}
            {usd(scene.understudy.cost + lead.cost)} where {modelName(scene.principal.model)} alone
            averaged {usd(scene.principal.meanCost)} on this task.
          </p>
        </>
      ) : (
        <>
          <h3>The principal takes the part</h3>
          <p className="body">
            The understudy's take is thrown away and {modelName(scene.principal.model)} does the
            task from the start. On this task it averaged {usd(scene.principal.meanCost)} and was
            right on {scene.principal.passed} of {scene.principal.runs} recorded runs.
          </p>
        </>
      );
    case "key":
      return (
        <>
          <h3>
            The answer key{" "}
            <span className="aside">
              {scene.answerKey.scoredPassed} of {scene.answerKey.scored} checks pass on the
              understudy's take
            </span>
          </h3>
          {scene.answerKey.failed.length > 0 ? (
            <ul className="problems problems-key">
              {scene.answerKey.failed.map((assertion, index) => (
                <li key={index}>{describeAssertion(assertion)}</li>
              ))}
            </ul>
          ) : (
            <p className="body">Every check passes. The understudy's work was right.</p>
          )}
          {notes.mistake && <p className="body">{notes.mistake}</p>}
        </>
      );
  }
}

interface Props {
  play: Play;
  beatIndex: number;
  notes: SceneNotes;
}

export function Score(props: Props) {
  const { play, beatIndex } = props;
  const { scene, lead } = play;
  const redone = !lead.accepted;
  const bill = [
    { who: "Understudy", amount: beatIndex >= 1 ? scene.understudy.cost : null },
    { who: "Conductor", amount: beatIndex >= 3 ? lead.cost : null },
    { who: "Principal", amount: beatIndex >= 4 ? (redone ? scene.principal.meanCost : 0) : null },
  ];
  const total = bill.reduce((sum, line) => sum + (line.amount ?? 0), 0);

  return (
    <div className="score">
      <div className="detail" key={`${scene.task}:${scene.trial}:${beatIndex}`}>
        <Detail {...props} />
      </div>
      <dl className="bill">
        {bill.map((line) => (
          <div key={line.who}>
            <dt>{line.who}</dt>
            <dd>{line.amount === null ? "…" : line.amount === 0 ? "not called" : usd(line.amount)}</dd>
          </div>
        ))}
        <div className="bill-total">
          <dt>Paid so far</dt>
          <dd>{usd(total)}</dd>
        </div>
        <div className="bill-compare">
          <dt>{modelName(scene.principal.model)} alone</dt>
          <dd>{usd(scene.principal.meanCost)}</dd>
        </div>
      </dl>
    </div>
  );
}
