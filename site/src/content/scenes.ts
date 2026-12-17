// The words written by hand about each replayed attempt. Every number shown beside them
// comes from data/recordings.json.

export interface SceneNotes {
  numeral: string;
  title: string;
  line: string;
  /** What the answer key caught, in plain words. Checked against the recorded session. */
  mistake?: string;
}

const WRONG_CHANNEL =
  "The VP of Finance had moved this cycle's tally to #budget-governance, in a private channel the understudy never opened. It posted the total in #finance-alerts, the channel the request named.";

export const SCENE_NOTES: Record<string, SceneNotes> = {
  "finance.budget_reallocation:2": {
    numeral: "I",
    title: "A wrong note gets through",
    line: "The understudy posts a total in the wrong Slack channel. The best conductor hears nothing wrong.",
    mistake: WRONG_CHANNEL,
  },
  "finance.budget_reallocation:1": {
    numeral: "II",
    title: "The same wrong note, stopped",
    line: "The same task and the same mistake on another take. This time the same conductor stops it.",
    mistake: WRONG_CHANNEL,
  },
  "finance.xero_bill_cap_v2:3": {
    numeral: "III",
    title: "A clean take, stopped anyway",
    line: "The understudy gets this one right. The conductor stops it, and the principal is paid to play it again.",
  },
  "sales.docusign_void_and_resend:1": {
    numeral: "IV",
    title: "A clean take, waved on",
    line: "The case the whole idea depends on: right work, heard as right, delivered for a fraction of the price.",
  },
};

export function notesFor(task: string, trial: number): SceneNotes {
  const notes = SCENE_NOTES[`${task}:${trial}`];
  if (!notes) throw new Error(`no notes written for ${task}, trial ${trial}`);
  return notes;
}
