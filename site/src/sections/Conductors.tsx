// Pick a reviewer and move its bar. Every point on the chart is a recorded outcome: the
// browser only looks them up.

import { useState } from "react";

import { LEAD_CHECK, recordings, row, type Check, type SweepPoint } from "../data";
import { percent, perThousand } from "../format";
import { conductorLabel } from "../stage/beats";
import { useWidth } from "../useWidth";

interface Point {
  saved: number;
  shippedErrors: number;
}

const Y_MAX = 0.7;
const Y_TICKS = [0, 0.2, 0.4, 0.6];
const X_TICKS = [-0.1, 0, 0.1, 0.2, 0.3, 0.4];
const X_MIN = -0.15;
const X_MAX = 0.44;

function Chart({ selected, bar }: { selected: Check; bar: number }) {
  const [ref, width] = useWidth<HTMLDivElement>(720);
  const narrow = width < 520;
  const height = Math.round(Math.max(260, Math.min(400, width * 0.56)));
  const margin = { top: 16, right: 16, bottom: 44, left: narrow ? 38 : 48 };
  const x = (saved: number) =>
    margin.left + ((saved - X_MIN) / (X_MAX - X_MIN)) * (width - margin.left - margin.right);
  const y = (share: number) =>
    height - margin.bottom - (share / Y_MAX) * (height - margin.top - margin.bottom);
  const path = (points: Point[]) =>
    points.map((p, i) => `${i ? "L" : "M"}${x(p.saved).toFixed(1)} ${y(p.shippedErrors).toFixed(1)}`).join("");

  const current = selected.sweep[bar]!;
  const oracle = row("answer-key");
  const curve = recordings.rehearsalCurve;
  // Label the ends of the rehearsal line and the gate the page's headline uses.
  const labelled = new Set([1, 3, curve.length]);

  return (
    <div className="chart" ref={ref}>
      <svg width={width} height={height} role="img" aria-labelledby="chart-title">
        <title id="chart-title">
          Wrong work shipped against money saved, for each reviewer at every bar and for the
          rehearsal gate
        </title>

        {Y_TICKS.map((tick) => (
          <g key={tick}>
            <line className="grid" x1={margin.left} x2={width - margin.right} y1={y(tick)} y2={y(tick)} />
            <text className="tick" x={margin.left - 8} y={y(tick)} textAnchor="end" dominantBaseline="middle">
              {percent(tick)}
            </text>
          </g>
        ))}
        {X_TICKS.filter((tick) => !narrow || Math.round(tick * 10) % 2 === 0).map((tick) => (
          <text key={tick} className="tick" x={x(tick)} y={height - margin.bottom + 18} textAnchor="middle">
            {perThousand(tick)}
          </text>
        ))}
        <line className="zero" x1={x(0)} x2={x(0)} y1={margin.top} y2={height - margin.bottom} />
        <text className="axis" x={width - margin.right} y={height - 6} textAnchor="end">
          saved per 1,000 tasks against Opus alone
        </text>
        <text className="axis" x={margin.left} y={margin.top - 4}>
          wrong work shipped
        </text>

        {recordings.checks
          .filter((check) => check !== selected)
          .map((check) => (
            <path key={check.check} className="line-other" d={path(check.sweep)} />
          ))}
        <path className="line-selected" d={path(selected.sweep)} />

        <path className="line-rehearsal" d={path(curve)} />
        {curve.map((gate) => (
          <g key={gate.rehearsals}>
            <circle className="dot-rehearsal" cx={x(gate.saved)} cy={y(gate.shippedErrors)} r="3.5" />
            {labelled.has(gate.rehearsals) && (
              <text
                className="label-rehearsal"
                x={x(gate.saved) + (gate.rehearsals === curve.length ? 2 : 8)}
                y={y(gate.shippedErrors) + (gate.rehearsals === curve.length ? -10 : 14)}
                textAnchor={gate.rehearsals === curve.length ? "middle" : "start"}
              >
                {gate.rehearsals}
              </text>
            )}
          </g>
        ))}

        <circle className="ring" cx={x(0)} cy={y(0)} r="5" />
        <text className="label" x={x(0) - 12} y={y(0) - 10} textAnchor="end">
          Opus alone
        </text>
        <circle className="ring" cx={x(oracle.saved)} cy={y(0)} r="5" />
        <text className="label" x={x(oracle.saved) + 9} y={y(0) - 10}>
          answer key
        </text>

        <circle className="dot-current" cx={x(current.saved)} cy={y(current.shippedErrors)} r="7" />
      </svg>
      <ul className="legend">
        <li>
          <span className="swatch swatch-selected" />
          {conductorLabel(selected)}, at every bar
        </li>
        <li>
          <span className="swatch swatch-other" />
          the other reviewers
        </li>
        <li>
          <span className="swatch swatch-rehearsal" />
          no reviewer: 1 to {curve.length} clean rehearsals first
        </li>
      </ul>
    </div>
  );
}

function Readout({ label, value, strong = false }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className={strong ? "readout readout-strong" : "readout"}>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

function sentence(check: Check, point: SweepPoint): string {
  const who = conductorLabel(check);
  if (point.fallbacks === 1) {
    return `At this bar ${who} stops every take, so Opus does all the work and the reading is paid on top.`;
  }
  if (point.saved <= 0) {
    return `At this bar ${who} costs ${perThousand(-point.saved)} more per 1,000 tasks than Opus alone and still ships wrong work on ${percent(point.shippedErrors)} of tasks.`;
  }
  return `At this bar ${who} saves ${perThousand(point.saved)} per 1,000 tasks and ships wrong work on ${percent(point.shippedErrors)} of them.`;
}

export function Conductors() {
  const [checkName, setCheckName] = useState(LEAD_CHECK);
  const [bar, setBar] = useState(recordings.acceptAt);
  const selected = recordings.checks.find((check) => check.check === checkName)!;
  const point = selected.sweep[bar]!;
  const opus = row("expensive-only");
  // Whether any reviewer at any bar is both cheaper than Opus alone and at least as accurate.
  const anyWinner = recordings.checks.some((check) =>
    check.sweep.some((candidate) => candidate.saved > 0 && candidate.correct >= opus.correct),
  );

  return (
    <section className="section" id="conductors" aria-labelledby="conductors-title">
      <header className="section-head">
        <p className="eyebrow">The conductors</p>
        <h2 id="conductors-title">Five reviewers. Move the bar yourself.</h2>
        <p className="lede">
          Each reviewer reads a take and says how sure it is, from 0 to 100, that the work is
          completely right. Takes at or above the bar go on, and Opus redoes the rest.
          {!anyWinner &&
            " No reviewer at any bar is both cheaper than Opus alone and as accurate."}
        </p>
      </header>

      <div className="bench">
        <div className="bench-controls">
          <ul className="reviewers" role="radiogroup" aria-label="Reviewer">
            {recordings.checks
              .toSorted((a, b) => b.rankingSkill - a.rankingSkill)
              .map((check) => (
                <li key={check.check}>
                  <button
                    role="radio"
                    aria-checked={check === selected}
                    className="reviewer"
                    onClick={() => setCheckName(check.check)}
                  >
                    <span className="reviewer-name">{conductorLabel(check)}</span>
                    <span className="reviewer-facts">
                      ranks right above wrong {percent(check.rankingSkill)} of the time ·{" "}
                      {perThousand(check.readCost)} per 1,000 reads
                    </span>
                  </button>
                </li>
              ))}
          </ul>

          <label className="bar-control">
            <span className="bar-label">
              The bar <output>{bar}</output>
              {bar === recordings.acceptAt && <em>fixed before any take was scored</em>}
            </span>
            <input
              type="range"
              min={0}
              max={100}
              value={bar}
              style={{ "--fill": `${bar}%` } as React.CSSProperties}
              onChange={(event) => setBar(Number(event.target.value))}
            />
            <span className="bar-ends">
              <span>0, everything goes on</span>
              <span>100, nothing does</span>
            </span>
          </label>
        </div>

        <div className="bench-result">
          <Chart selected={selected} bar={bar} />
          <p className="verdict-line" aria-live="polite">
            {sentence(selected, point)}
          </p>
          <dl className="readouts">
            <Readout label="Cost per 1,000 tasks" value={perThousand(point.cost)} strong />
            <Readout label="Tasks done right" value={percent(point.correct)} />
            <Readout label="Wrong work shipped" value={percent(point.shippedErrors)} />
            <Readout label="Redone by Opus" value={percent(point.fallbacks)} />
            <Readout label="Right work thrown away" value={percent(point.needlessRedos)} />
          </dl>
          <p className="fine">
            Reviewers are scored on the {recordings.judgedAttempts} takes they read, three per
            task. The rehearsal line is scored on all {recordings.cheap.runs}. Opus alone costs{" "}
            {perThousand(opus.cost)} per 1,000 tasks and gets {percent(opus.correct)} right.
            {selected.unreadable > 0 &&
              ` ${selected.unreadable} of this reviewer's replies ran out of room before a verdict and count as a stop.`}
          </p>
        </div>
      </div>
    </section>
  );
}
