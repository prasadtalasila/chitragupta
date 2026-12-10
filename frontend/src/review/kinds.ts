// The kinds the server always lists; only these get a command to run them.
export const KINDS = ["agenda", "coverage", "provenance", "support", "synthesis", "uncited", "verbatim", "quotation"] as const;

// A kind's row label: its word, capitalised.
export function kindLabel(kind: string): string {
  return kind.charAt(0).toUpperCase() + kind.slice(1);
}

// The agenda and provenance file their report on every run; the others only with --write.
const FILED = new Set(["agenda", "provenance"]);
const SAFE = /^[\w@%+=:,./-]+$/;

function quoted(word: string): string {
  return SAFE.test(word) ? word : `'${word.replaceAll("'", `'\\''`)}'`;
}

// The command that files a kind's report; coverage needs a query the page cannot know.
export function commandFor(kind: string, draft: string): string | null {
  if (!(KINDS as readonly string[]).includes(kind)) return null;
  const path = quoted(draft);
  const base = `python -m chitragupta.review ${kind}`;
  if (kind === "verbatim") return `${base} scan ${path} --write`;
  if (kind === "coverage") return `${base} ${path} --query "…" --write`;
  return FILED.has(kind) ? `${base} ${path}` : `${base} ${path} --write`;
}
