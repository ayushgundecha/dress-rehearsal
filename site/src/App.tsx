import { LEAD_CHECK, recordings, row } from "./data";
import { percent, perThousand } from "./format";
import { Stage } from "./stage/Stage";

function Hero() {
  const opus = row("expensive-only");
  const unchecked = row("no-check");
  const oracle = row("answer-key");
  const reviewer = row(LEAD_CHECK);
  const rehearsed = row("history");
  const runs = recordings.cheap.runs + recordings.expensive.runs;

  const figures = [
    {
      value: perThousand(opus.cost),
      caption: "per 1,000 tasks when Opus does every task. The bill to beat.",
    },
    {
      value: perThousand(oracle.saved),
      caption: "saved per 1,000 if an answer key picks which takes Opus redoes. No production system has one.",
    },
    {
      value: percent(reviewer.shippedErrors),
      caption: `of tasks ship wrong work when the best model reviewer picks instead, to save ${perThousand(reviewer.saved)}.`,
    },
    {
      value: perThousand(rehearsed.saved),
      caption: `saved by rehearsing first: the understudy only gets tasks it passed in two graded run-throughs. ${percent(rehearsed.correct)} of tasks come out right, ${
        percent(rehearsed.correct) === percent(opus.correct)
          ? "the same as Opus alone"
          : `against ${percent(opus.correct)} for Opus alone`
      }.`,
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
