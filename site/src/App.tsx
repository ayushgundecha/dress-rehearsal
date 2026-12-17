import { LEAD_CHECK, recordings, row } from "./data";
import { percent, perThousand } from "./format";
import { AUTHOR_SITE, ORCHESTRA_POST, REPOSITORY } from "./links";
import { Backstage } from "./sections/Backstage";
import { Conductors } from "./sections/Conductors";
import { Rehearsals } from "./sections/Rehearsals";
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
      <nav className="masthead" aria-label="Sections">
        <span className="wordmark">Dress Rehearsal</span>
        <span className="nav-links">
          <a href="#stage">Stage</a>
          <a href="#conductors">Conductors</a>
          <a href="#rehearsals">Rehearsals</a>
          <a href="#backstage">Backstage</a>
          <a href={REPOSITORY}>GitHub</a>
        </span>
      </nav>
      <h1>
        The understudy costs {Math.round(opus.cost / unchecked.cost)}× less.{" "}
        <em>Who decides when it goes on?</em>
      </h1>
      <p className="standfirst">
        Orchestra’s <a href={ORCHESTRA_POST}>post on shortlisting models</a> prices a cheap model
        with Opus redoing its failures, and adds in a footnote that “a fallback only works when
        you can tell.” That line stayed with me, so I measured what telling costs: Haiku 5.5 and
        Opus 5.5 on Zapier’s AutomationBench, {runs} recorded runs, every number recomputable
        from the files.
      </p>
      <dl className="figures">
        {figures.map((figure) => (
          <div
            key={figure.caption}
            className={figure.highlight ? "figure-cell highlight" : "figure-cell"}
          >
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
        <Conductors />
        <Rehearsals />
        <Backstage />
      </main>
      <footer className="colophon">
        <span>
          Built by <a href={AUTHOR_SITE}>Ayush Gundecha</a>, December 2026. Corrections welcome.
        </span>
        <span>
          <a href={REPOSITORY}>Code and recordings</a>
        </span>
      </footer>
    </div>
  );
}
