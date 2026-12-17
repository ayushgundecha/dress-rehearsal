// Every recorded take of every task, and what a gate that asks for clean rehearsals does
// with them.

import { useState } from "react";

import { LEAD_CHECK, recordings, row } from "../data";
import { modelName, percent, perThousand } from "../format";

function Marks({ takes, small = false }: { takes: boolean[]; small?: boolean }) {
  return (
    <span className={small ? "marks marks-small" : "marks"} aria-hidden="true">
      {takes.map((passed, index) => (
        <i key={index} className={passed ? "mark mark-pass" : "mark"} />
      ))}
    </span>
  );
}

export function Rehearsals() {
  const reviewer = row(LEAD_CHECK);
  const curve = recordings.rehearsalCurve;
  // Open on the gate the headline compares with the reviewer.
  const matched = curve.reduce((closest, candidate) =>
    Math.abs(candidate.saved - reviewer.saved) < Math.abs(closest.saved - reviewer.saved)
      ? candidate
      : closest,
  );
  const [asked, setAsked] = useState(matched.rehearsals);
  const gate = curve.find((candidate) => candidate.rehearsals === asked)!;
  const opus = row("expensive-only");
  const tasks = recordings.tasks.toSorted(
    (a, b) => b.cheap.filter(Boolean).length - a.cheap.filter(Boolean).length,
  );
  const takes = recordings.cheap.trials;
  const never = tasks.filter((task) => !task.cheap.some(Boolean)).length;
  const always = tasks.filter((task) => task.cheap.every(Boolean)).length;

  return (
    <section className="section" id="rehearsals" aria-labelledby="rehearsals-title">
      <header className="section-head">
        <p className="eyebrow">The rehearsal sheet</p>
        <h2 id="rehearsals-title">Decide before the curtain, not after</h2>
        <p className="lede">
          The understudy’s results are lopsided by task: over {takes} takes it never passes{" "}
          {never} of the {tasks.length} tasks and always passes {always}. So grade a few
          run-throughs of each task first, and only hand the understudy the tasks it got right
          every time. Nothing is checked while serving.
        </p>
      </header>

      <div className="gate">
        <div className="gate-control">
          <span className="bar-label">Clean rehearsals asked for</span>
          <div className="stepper" role="radiogroup" aria-label="Clean rehearsals asked for">
            {curve.map((candidate) => (
              <button
                key={candidate.rehearsals}
                role="radio"
                aria-checked={candidate.rehearsals === asked}
                className="step"
                onClick={() => setAsked(candidate.rehearsals)}
              >
                {candidate.rehearsals}
              </button>
            ))}
          </div>
        </div>
        <dl className="readouts">
          <div className="readout readout-strong">
            <dt>Saved per 1,000 tasks</dt>
            <dd>
              {perThousand(gate.saved)}
              <small>
                {perThousand(gate.savedLow)} to {perThousand(gate.savedHigh)}
              </small>
            </dd>
          </div>
          <div className="readout">
            <dt>Wrong work shipped</dt>
            <dd>{percent(gate.shippedErrors)}</dd>
          </div>
          <div className="readout">
            <dt>Tasks done right</dt>
            <dd>
              {percent(gate.correct)}
              <small>Opus alone {percent(opus.correct)}</small>
            </dd>
          </div>
          <div className="readout">
            <dt>Takes the understudy plays</dt>
            <dd>{percent(1 - gate.fallbacks)}</dd>
          </div>
        </dl>
      </div>

      <div className="sheet" role="table" aria-label="Every recorded take of every task">
        <div className="sheet-row sheet-head" role="row">
          <span role="columnheader">Task</span>
          <span role="columnheader">
            {modelName(recordings.cheap.model)}, {takes} takes
          </span>
          <span role="columnheader" className="sheet-opus">
            {modelName(recordings.expensive.model)}
          </span>
          <span role="columnheader" className="sheet-share">
            Goes on at this gate
          </span>
        </div>
        {tasks.map((task) => {
          const [domain, name] = task.task.split(".") as [string, string];
          const passes = task.cheap.filter(Boolean).length;
          const share = task.handed[asked - 1]!;
          return (
            <div className="sheet-row" role="row" key={task.task}>
              <span className="task-name" role="cell">
                <span className="task-domain">{domain}</span> {name.replaceAll("_", " ")}
              </span>
              <span role="cell" aria-label={`${passes} of ${task.cheap.length} takes passed`}>
                <Marks takes={task.cheap} />
              </span>
              <span
                role="cell"
                className="sheet-opus"
                aria-label={`${task.expensive.filter(Boolean).length} of ${task.expensive.length} takes passed`}
              >
                <Marks takes={task.expensive} small />
              </span>
              <span className="sheet-share" role="cell">
                <span className="share-track" aria-hidden="true">
                  <span className="share-fill" style={{ width: `${share * 100}%` }} />
                </span>
                <span className="share-value">{share < 0.005 ? "never" : percent(share)}</span>
              </span>
            </div>
          );
        })}
      </div>
      <p className="fine">
        A filled mark is a take the benchmark’s answer key passed, and the bar beside it is how
        often that task’s takes go to the understudy at the chosen gate. Each take is decided from
        other takes of the same task and never from itself, averaged over every way of choosing
        the rehearsals. The saving is against Opus alone, with a 95% interval from resampling
        tasks.
      </p>
    </section>
  );
}
