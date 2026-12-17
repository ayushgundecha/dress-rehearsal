// The shape of data/recordings.json, which `rehearsal export` writes from the recordings.
// Nothing here is computed in the browser except formatting.

import raw from "./data/recordings.json";

export interface Row {
  key: string;
  /** USD per task. */
  cost: number;
  saved: number;
  savedLow: number;
  savedHigh: number;
  correct: number;
  shippedErrors: number;
  needlessRedos: number;
  fallbacks: number;
}

export interface ModelRuns {
  model: string;
  runs: number;
  passed: number;
  tasks: number;
  trials: number;
}

export interface Change {
  method: string;
  url: string;
  body: unknown;
}

export type View = "summary" | "draft" | "transcript";

export interface Conductor {
  check: string;
  view: View;
  judge: string;
  confidence: number;
  accepted: boolean;
  cost: number;
  problems: string[];
  reply: string;
}

export interface Assertion {
  type: string;
  params: Record<string, unknown>;
}

export interface Scene {
  task: string;
  trial: number;
  request: string;
  understudy: {
    model: string;
    cost: number;
    toolCalls: number;
    summary: string;
    changes: Change[];
  };
  conductors: Conductor[];
  answerKey: { passed: boolean; scored: number; scoredPassed: number; failed: Assertion[] };
  principal: { model: string; runs: number; passed: number; meanCost: number };
}

export interface SweepPoint {
  acceptAt: number;
  cost: number;
  saved: number;
  correct: number;
  shippedErrors: number;
  needlessRedos: number;
  fallbacks: number;
}

export interface Check {
  check: string;
  view: View;
  judge: string;
  /** The chance it is more confident in a right attempt than in a wrong one. */
  rankingSkill: number;
  /** USD per attempt read. */
  readCost: number;
  /** Replies with no readable verdict, which count as a stop. */
  unreadable: number;
  sweep: SweepPoint[];
}

export interface Recordings {
  cheap: ModelRuns;
  expensive: ModelRuns;
  acceptAt: number;
  judgedAttempts: number;
  comparison: Row[];
  /** The answer key deciding on every recorded attempt. */
  ceiling: Row;
  rehearsalCurve: (Row & { rehearsals: number })[];
  checks: Check[];
  /** `handed[k - 1]` is how often the task's takes go to the cheap model at k rehearsals. */
  tasks: { task: string; cheap: boolean[]; expensive: boolean[]; handed: number[] }[];
  scenes: Scene[];
}

export const recordings = raw as unknown as Recordings;

export function row(key: string): Row {
  const found = recordings.comparison.find((candidate) => candidate.key === key);
  if (!found) throw new Error(`no comparison row named ${key}`);
  return found;
}

/** The check the stage treats as its conductor: the one that told right from wrong best. */
export const LEAD_CHECK = "transcript-read-by-claude-opus-5-5";
