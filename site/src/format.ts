/** A cost for one attempt, such as $0.014 or $0.32. */
export function usd(amount: number): string {
  const digits = Math.abs(amount) < 0.1 ? 3 : 2;
  return `$${amount.toFixed(digits)}`;
}

/** A cost per task shown per 1,000 tasks, such as $426. */
export function perThousand(amount: number): string {
  const rounded = Math.round(amount * 1000);
  return `${rounded < 0 ? "−" : ""}$${Math.abs(rounded).toLocaleString("en-US")}`;
}

export function percent(share: number): string {
  const value = share * 100;
  return `${value >= 10 || Number.isInteger(value) ? Math.round(value) : value.toFixed(1)}%`;
}

const MODEL_NAMES: Record<string, string> = {
  "claude-haiku-5-5": "Haiku 5.5",
  "claude-opus-5-5": "Opus 5.5",
};

export function modelName(model: string): string {
  return MODEL_NAMES[model] ?? model;
}

export function firstSentence(text: string): string {
  const end = text.search(/[.?!](\s|$)/);
  return end === -1 ? text : text.slice(0, end + 1);
}
