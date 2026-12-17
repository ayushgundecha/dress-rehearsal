import { LEAD_CHECK, recordings, row } from "./data";
import { percent, perThousand } from "./format";
import { Stage } from "./stage/Stage";

function Hero() {
  const opus = row("expensive-only");
  const unchecked = row("no-check");
  const oracle = recordings.ceiling;
  const reviewer = row(LEAD_CHECK);
  // The rehearsal gate that saves about what the reviewer saves, so the two can be
  // compared on the wrong work they let through.
  const rehearsed = recordings.rehearsalCurve.reduce((closest, candidate) =>
    Math.abs(candidate.saved - reviewer.saved) < Math.abs(closest.saved - reviewer.saved)
      ? candidate
      : closest,
  );
  const runs = recordings.cheap.runs + recordings.expensive.runs;

  const figures = [
    {
      value: perThousand(opus.cost),
      caption: "per 1,000 tasks when Opus does every task. The bill to beat.",
    },
    {
      value: perThousand(oracle.saved),
      caption:
        "saved per 1,000 if an answer key picks which takes Opus redoes. No production system has one.",
    },
    {
      value: percent(reviewer.shippedErrors),
      caption: `of tasks ship wrong work when the best model reviewer picks instead, to save ${perThousand(reviewer.saved)}.`,
    },
    {
      value: percent(rehearsed.shippedErrors),
      caption: `ship wrong work for about the same saving (${perThousand(rehearsed.saved)}) when nobody reviews at all: the understudy only gets tasks it passed in ${rehearsed.rehearsals} graded rehearsals first.`,
      highlight: true,
    },
  ];

  return (
    <header className="hero">
      <nav className="masthead">
        <span className="wordmark">Dress Rehearsal</span>
        <span className="byline">Ayush Gundecha, December 2026</span>
      </nav>
      <h1>
        The understudy costs {Math.round(opus.cost / unchecked.cost)}× less.{" "}
        <em>Who decides when it goes on?</em>
      </h1>
      <p className="standfirst">
        Orchestra’s post on shortlisting models prices a cheap model with Opus redoing its
        failures, and notes that a fallback only works when you can tell. That line stayed with
        me, so I spent the holidays measuring what telling costs: Haiku 5.5 and Opus 5.5 on
        Zapier’s AutomationBench, {runs} recorded runs, every number recomputable from the files.
      </p>
      <dl className="figures">
        {figures.map((figure) => (
          <div key={figure.caption} className={figure.highlight ? "figure-cell highlight" : "figure-cell"}>
            <dt>{figure.value}</dt>
            <dd>{figure.caption}</dd>
          </div>
        ))}
      </dl>
    </header>
  );
}

export function App() {
  return (
    <div className="page">
      <Hero />
      <main>
        <Stage />
      </main>
      <footer className="colophon">
        Nothing on this page calls a model. Every number is computed from recorded runs by one
        command in the repository.
      </footer>
    </div>
  );
}
