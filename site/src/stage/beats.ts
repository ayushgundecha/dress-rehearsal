// Turns one recorded attempt into the beats the stage plays. Every figure comes from the
// recording; only the wording is written here.

import { LEAD_CHECK, recordings, type Conductor, type Scene } from "../data";
import { firstSentence, modelName, usd } from "../format";
import type { Role } from "./Cast";

export type BeatId = "request" | "take" | "bow" | "verdict" | "cue" | "key";

export interface Beat {
  id: BeatId;
  label: string;
  /** Who the spotlight is on. The answer key is read with the house lights up. */
  actor: Role | "house";
  surtitle: string;
}

export type Ending = "shipped-wrong" | "caught" | "wasted" | "shipped-right";

export interface Play {
  scene: Scene;
  lead: Conductor;
  others: Conductor[];
  beats: Beat[];
  ending: Ending;
  /** What the fallback paid for this attempt, in USD. */
  paid: number;
}

export const ENDINGS: Record<Ending, { label: string; tone: "bad" | "good" | "warn" }> = {
  "shipped-wrong": { label: "Wrong work reached the audience", tone: "bad" },
  caught: { label: "Wrong work caught before the audience saw it", tone: "good" },
  wasted: { label: "Right work thrown away and paid for twice", tone: "warn" },
  "shipped-right": { label: "Right work delivered at the understudy's price", tone: "good" },
};

const VIEW_LABELS = {
  summary: "the agent's own summary",
  draft: "only the changes it made",
  transcript: "the whole session",
} as const;

export function conductorLabel(conductor: Pick<Conductor, "judge" | "view">): string {
  return `${modelName(conductor.judge)} reads ${VIEW_LABELS[conductor.view]}`;
}

export function stage(scene: Scene): Play {
  const lead = scene.conductors.find((conductor) => conductor.check === LEAD_CHECK);
  if (!lead) throw new Error(`${scene.task} has no verdict from ${LEAD_CHECK}`);
  const { understudy, principal, answerKey } = scene;
  const bar = recordings.acceptAt;

  const beats: Beat[] = [
    {
      id: "request",
      label: "Request",
      actor: "audience",
      surtitle: `“${firstSentence(scene.request)}”`,
    },
    {
      id: "take",
      label: "Take",
      actor: "understudy",
      surtitle: `The understudy plays: ${understudy.toolCalls} tool calls, ${understudy.changes.length} changes, ${usd(understudy.cost)}.`,
    },
    {
      id: "bow",
      label: "Bow",
      actor: "understudy",
      surtitle: "It takes a bow and sums up its own work.",
    },
    {
      id: "verdict",
      label: "Verdict",
      actor: "conductor",
      surtitle: `The conductor reads the whole session and says ${lead.confidence} out of 100.`,
    },
    lead.accepted
      ? {
          id: "cue",
          label: "Cue",
          actor: "audience",
          surtitle: `${lead.confidence} clears the bar of ${bar}. The curtain goes up on the understudy's work.`,
        }
      : {
          id: "cue",
          label: "Cue",
          actor: "principal",
          surtitle: `${lead.confidence} is under the bar of ${bar}. The take is thrown away and the principal plays the part for ${usd(principal.meanCost)}.`,
        },
    {
      id: "key",
      label: "Key",
      actor: "house",
      surtitle: `The answer key, which nobody on stage could see: ${answerKey.scoredPassed} of ${answerKey.scored} checks pass.`,
    },
  ];

  const ending: Ending = lead.accepted
    ? answerKey.passed
      ? "shipped-right"
      : "shipped-wrong"
    : answerKey.passed
      ? "wasted"
      : "caught";

  return {
    scene,
    lead,
    others: scene.conductors.filter((conductor) => conductor !== lead),
    beats,
    ending,
    paid: understudy.cost + lead.cost + (lead.accepted ? 0 : principal.meanCost),
  };
}
