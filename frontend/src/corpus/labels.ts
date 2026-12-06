// Display only: the ledger's statuses as words. The page never decides a status; it sends one.
const WORDS: Readonly<Record<string, string>> = {
  parsed: "Parsed",
  no_pdf: "No PDF",
  discovered: "Not yet parsed",
  parse_failed: "Parse failed",
};

export function statusWord(status: string): string {
  return WORDS[status] ?? status;
}

export function countLine(shown: number, total: number): string {
  const papers = `${total} paper${total === 1 ? "" : "s"}`;
  return shown === total ? papers : `${shown} of ${papers}`;
}

export function matchLine(count: number): string {
  return count === 1 ? "1 paper matches" : `${count} papers match`;
}
