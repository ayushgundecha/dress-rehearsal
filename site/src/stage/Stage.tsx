import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";

import { notesFor } from "../content/scenes";
import { recordings } from "../data";
import { modelName, usd } from "../format";
import { Figure, ROLES, type Role } from "./Cast";
import { Score } from "./Score";
import { ENDINGS, stage, type Play } from "./beats";

const BEAT_MS = 3600;

const NAMES: Record<Role, string> = {
  understudy: "Understudy",
  conductor: "Conductor",
  principal: "Principal",
  audience: "Audience",
};

function prefersReducedMotion(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/** What each figure has to show for itself once its beat has passed. */
function tags(play: Play, beatIndex: number): Partial<Record<Role, string>> {
  const { scene, lead } = play;
  return {
    understudy: beatIndex >= 1 ? usd(scene.understudy.cost) : undefined,
    conductor: beatIndex >= 3 ? `${lead.confidence} / 100` : undefined,
    principal: beatIndex >= 4 && !lead.accepted ? usd(scene.principal.meanCost) : undefined,
    audience: beatIndex >= 4 ? "delivered" : undefined,
  };
}

export function Stage() {
  const plays = useMemo(() => recordings.scenes.map(stage), []);
  const [sceneIndex, setSceneIndex] = useState(0);
  const play = plays[sceneIndex]!;
  const last = play.beats.length - 1;
  // Without motion there is no replay to watch, so the stage opens on the ending.
  const [beatIndex, setBeatIndex] = useState(() => (prefersReducedMotion() ? last : 0));
  const [playing, setPlaying] = useState(false);
  const theatre = useRef<HTMLDivElement>(null);
  const hasStarted = useRef(false);

  const beat = play.beats[beatIndex]!;
  const notes = notesFor(play.scene.task, play.scene.trial);
  const ending = ENDINGS[play.ending];
  const atEnd = beatIndex === last;

  // The first replay starts by itself when the stage scrolls into view.
  useEffect(() => {
    const element = theatre.current;
    if (!element || prefersReducedMotion()) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting && !hasStarted.current) {
          hasStarted.current = true;
          setPlaying(true);
        }
      },
      { threshold: 0.6 },
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!playing) return;
    if (atEnd) {
      setPlaying(false);
      return;
    }
    const timer = window.setTimeout(() => setBeatIndex((index) => index + 1), BEAT_MS);
    return () => window.clearTimeout(timer);
  }, [playing, beatIndex, atEnd]);

  function goTo(index: number) {
    hasStarted.current = true;
    setPlaying(false);
    setBeatIndex(Math.max(0, Math.min(last, index)));
  }

  function chooseScene(index: number) {
    hasStarted.current = true;
    setSceneIndex(index);
    const reduced = prefersReducedMotion();
    setBeatIndex(reduced ? plays[index]!.beats.length - 1 : 0);
    setPlaying(!reduced);
  }

  function togglePlay() {
    hasStarted.current = true;
    if (atEnd) {
      setBeatIndex(0);
      setPlaying(true);
    } else {
      setPlaying((current) => !current);
    }
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === "ArrowRight") goTo(beatIndex + 1);
    if (event.key === "ArrowLeft") goTo(beatIndex - 1);
  }

  const shown = tags(play, beatIndex);
  const houseLights = beat.actor === "house";
  const stopped = beatIndex >= 3 && !play.lead.accepted;
  // What the audience ended up holding: the understudy's take, or the principal's redo.
  const delivered = play.lead.accepted
    ? play.scene.answerKey.passed
      ? "good"
      : "bad"
    : play.scene.principal.passed === play.scene.principal.runs
      ? "good"
      : "warn";

  return (
    <section className="stage-section" id="stage" aria-labelledby="stage-title">
      <header className="section-head">
        <p className="eyebrow">The stage</p>
        <h2 id="stage-title">Four takes, replayed from the recordings</h2>
        <p className="lede">
          {modelName(recordings.cheap.model)} attempts a real task from the benchmark.{" "}
          {modelName(play.lead.judge)} reads the whole session and decides whether the work goes on
          or gets redone. Then the answer key says who was right.
        </p>
      </header>

      <div className="scene-tabs" role="tablist" aria-label="Takes">
        {plays.map((candidate, index) => {
          const tab = notesFor(candidate.scene.task, candidate.scene.trial);
          return (
            <button
              key={`${candidate.scene.task}:${candidate.scene.trial}`}
              role="tab"
              aria-selected={index === sceneIndex}
              className="scene-tab"
              onClick={() => chooseScene(index)}
            >
              <span className="numeral">{tab.numeral}</span>
              <span className="scene-title">{tab.title}</span>
            </button>
          );
        })}
      </div>

      <div
        className={`theatre${houseLights ? " house-lights" : ""}`}
        ref={theatre}
        onKeyDown={onKeyDown}
      >
        <p className="scene-line">{notes.line}</p>

        <div className="boards" data-actor={beat.actor}>
          <div className="spot" aria-hidden="true" />
          <div className="curtain-line" aria-hidden="true" />
          {ROLES.map((role) => (
            <div
              key={role}
              className={`figure figure-${role}${beat.actor === role || houseLights ? " lit" : ""}`}
            >
              <span
                className={`tag${shown[role] ? " tag-on" : ""}${role === "audience" && atEnd ? ` tag-${delivered}` : ""}`}
              >
                {shown[role] ?? " "}
              </span>
              <Figure role={role} batonDown={stopped} />
              <span className="figure-name">{NAMES[role]}</span>
              <span className="figure-role">
                {role === "understudy" && modelName(play.scene.understudy.model)}
                {role === "conductor" && "the check"}
                {role === "principal" && modelName(play.scene.principal.model)}
                {role === "audience" && "the customer"}
              </span>
            </div>
          ))}
          <div className="floor" aria-hidden="true" />
        </div>

        <p className="surtitle" aria-live="polite" key={`${sceneIndex}-${beatIndex}`}>
          {beat.surtitle}
        </p>

        {atEnd && (
          <p className={`ending ending-${ending.tone}`}>
            <span className="ending-mark" aria-hidden="true" />
            {ending.label}
          </p>
        )}

        <div className="transport">
          <button className="play" onClick={togglePlay}>
            {playing ? "Pause" : atEnd ? "Replay" : "Play"}
          </button>
          <ol className="pips">
            {play.beats.map((candidate, index) => (
              <li key={candidate.id}>
                <button
                  className={`pip${index === beatIndex ? " pip-now" : ""}${index < beatIndex ? " pip-done" : ""}`}
                  aria-current={index === beatIndex ? "step" : undefined}
                  onClick={() => goTo(index)}
                >
                  <span className="pip-bar">
                    {index === beatIndex && playing && <span className="pip-fill" />}
                  </span>
                  <span className="pip-label">{candidate.label}</span>
                </button>
              </li>
            ))}
          </ol>
        </div>
      </div>

      <Score play={play} beatIndex={beatIndex} notes={notes} />
    </section>
  );
}
