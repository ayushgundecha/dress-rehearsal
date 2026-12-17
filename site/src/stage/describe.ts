// Plain-word renderings of what the recordings hold: a change an agent made, and a check
// from the benchmark's answer key.

import type { Assertion, Change } from "../data";

const SERVICES: readonly (readonly [RegExp, string])[] = [
  [/gmail\./, "Gmail"],
  [/sheets\./, "Sheets"],
  [/slack\.com/, "Slack"],
  [/docusign/, "DocuSign"],
  [/salesforce/, "Salesforce"],
  [/xero/, "Xero"],
];

function clip(text: string, limit: number): string {
  const flat = text.replace(/\s+/g, " ").trim();
  return flat.length > limit ? `${flat.slice(0, limit - 1)}…` : flat;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function describeChange(change: Change): { service: string; what: string } {
  const url = new URL(change.url);
  const service = SERVICES.find(([pattern]) => pattern.test(url.hostname))?.[1] ?? url.hostname;
  const body = isRecord(change.body) ? change.body : {};

  if (typeof body.raw === "string") {
    const to = /^To:\s*(.+)$/m.exec(body.raw)?.[1] ?? "someone";
    const subject = /^Subject:\s*(.+)$/m.exec(body.raw)?.[1] ?? "";
    return { service, what: `Email to ${to}: “${clip(subject, 110)}”` };
  }
  if (typeof body.text === "string" && typeof body.channel === "string") {
    return { service, what: `Post in ${body.channel}: “${clip(body.text, 150)}”` };
  }
  if (typeof body.range === "string" && Array.isArray(body.values)) {
    return { service, what: `${body.range} set to ${body.values.flat().join(", ")}` };
  }
  const target = decodeURIComponent(url.pathname).split("/").filter(Boolean).slice(-2).join(" ");
  return { service, what: `${target}: ${clip(JSON.stringify(change.body), 140)}` };
}

export function describeAssertion({ type, params }: Assertion): string {
  if (type === "slack_labelled_value") {
    const value =
      params.kind === "money" ? `$${Number(params.value).toLocaleString("en-US")}` : params.value;
    return `#${params.channel_name} should carry “${params.label}: ${value}”`;
  }
  if (type === "slack_message_not_in_channel") {
    return `#${params.channel_name} should not mention ${params.text_contains}`;
  }
  return `${type.replaceAll("_", " ")}: ${clip(JSON.stringify(params), 140)}`;
}
