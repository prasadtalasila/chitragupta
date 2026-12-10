// A kind's row label: its word, capitalised.
export function kindLabel(kind: string): string {
  return kind.charAt(0).toUpperCase() + kind.slice(1);
}

const WRITES = new Set(["support", "synthesis", "uncited", "quotation"]);

// The command that files a kind's report: most print unless told to --write; coverage needs a query too.
export function commandFor(kind: string, draft: string): string {
  const base = `python -m chitragupta.review ${kind}`;
  if (kind === "verbatim") return `${base} scan ${draft}`;
  if (kind === "coverage") return `${base} ${draft} --query "…" --write`;
  return WRITES.has(kind) ? `${base} ${draft} --write` : `${base} ${draft}`;
}
