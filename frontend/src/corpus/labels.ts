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
