// How the numbers were made, what they do not show, and how to recompute them.

import { LEAD_CHECK, recordings } from "../data";
import { AUTOMATIONBENCH, ORCHESTRA_POST, REPOSITORY } from "../links";
import { modelName } from "../format";

export function Backstage() {
  const { cheap, expensive } = recordings;
  const session = recordings.checks.find(
    (check) => check.view === "transcript" && check.check !== LEAD_CHECK,
  );

  return (
    <section className="section" id="backstage" aria-labelledby="backstage-title">
      <header className="section-head">
        <p className="eyebrow">Backstage</p>
        <h2 id="backstage-title">How it was measured, and where it falls short</h2>
      </header>

      <div className="backstage">
        <div>
          <h3>Method</h3>
          <ul className="notes">
            <li>
              The {cheap.tasks} public tasks of Zapier’s{" "}
              <a href={AUTOMATIONBENCH}>AutomationBench</a>, on its own harness, unmodified and
              pinned to one commit. {modelName(cheap.model)} did each task {cheap.trials} times
              and {modelName(expensive.model)} {expensive.trials} times, at medium effort. That
              is {cheap.runs + expensive.runs} runs, and none was cut short.
            </li>
            <li>
              Cost is priced one API request at a time from the harness’s request log, at
              Anthropic’s list prices on 17 December 2026, cache reads and writes included.
            </li>
            <li>
              The fallback accounting is the one in{" "}
              <a href={ORCHESTRA_POST}>Orchestra’s post</a>: a redone task costs what Opus spent
              on that task. One difference: Opus’s own misses are counted, so a redo is right
              as often as Opus was on that task.
            </li>
            <li>
              Each reviewer’s prompt and the bar of {recordings.acceptAt} were committed before
              any verdict was compared with the answer key, and were not tuned afterwards. A
              test confirms no reviewer is shown the benchmark’s checks or score.
            </li>
          </ul>
        </div>

        <div>
          <h3>What this does not show</h3>
          <ul className="notes">
            <li>
              {cheap.tasks} tasks from one benchmark is a small sample. The intervals are wide
              and the page shows them.
            </li>
            <li>
              The benchmark repeats the identical task. Production sees varying requests of one
              kind, so a clean rehearsal says less there than it does here.
            </li>
            <li>
              The rehearsals are graded by the benchmark’s answer key. In production the grader
              is an eval somebody wrote or generated, and it can be wrong too. That is the part
              I would most like to test next.
            </li>
            <li>
              Each reviewer is one prompt design. A better one may exist.
              {session &&
                session.unreadable > 0 &&
                ` ${session.unreadable} of ${modelName(session.judge)}’s ${recordings.judgedAttempts} session readings ran out of output room and count as a stop.`}
            </li>
            <li>
              Opus was recorded only {expensive.trials} times a task, so its cost and pass rate
              per task are rough.
            </li>
          </ul>
        </div>

        <div>
          <h3>Recompute it</h3>
          <p className="notes-lead">
            Every recorded run and every reviewer’s reply is in the repository. Nothing on this
            page calls a model.
          </p>
          <pre className="commands">
            <code>
              {`git clone ${REPOSITORY}\ncd dress-rehearsal\nuv sync\nuv run rehearsal score`}
            </code>
          </pre>
          <p className="notes-lead">
            <a href={REPOSITORY}>Read the code on GitHub</a>
          </p>
        </div>
      </div>
    </section>
  );
}
