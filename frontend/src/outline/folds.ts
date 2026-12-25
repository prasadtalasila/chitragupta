export const OUTLINE_MD = "outline.md";

export interface PickLine {
  line: number;
  citekey: string;
}

// A `picks:` or `queries:` label and its list; `last` is the list's last line that is not blank.
export interface LabelledList {
  kind: "picks" | "queries";
  section: string;
  line: number;
  last: number;
  picks: PickLine[];
}

export interface OutlineHeading {
  text: string;
  level: number;
  line: number;
  last: number;
}

const HEADING = /^(#{2,6})\s+(.*)$/;
const LABEL = /^(picks|queries):\s*$/i;
const PROSE = /^(brief|claim):/i;
const PICK = /^- `([^`\s]+)`, p\. (?:\d+|\?): \S/;

// The headings and pick lists of an outline's text, by the rules core/draft/dossier/_outline.py parses with. Lines
// count from 1. Read here and not from the core, as Edit folds text that is not saved yet.
export function outlineFolds(text: string): { headings: OutlineHeading[]; lists: LabelledList[] } {
  const headings: OutlineHeading[] = [];
  const lists: LabelledList[] = [];
  let open: OutlineHeading[] = [];
  let list: LabelledList | null = null;
  let commented = false;
  text.split("\n").forEach((raw, index) => {
    const line = raw.trimEnd();
    const at = index + 1;
    const start = line.trimStart();
    if (commented || start.startsWith("<!--")) {
      commented = !(commented ? line : start.slice(4)).includes("-->");
      return;
    }
    const heading = HEADING.exec(line);
    if (heading) {
      const level = heading[1]!.length;
      const found = { text: heading[2]!.trim(), level, line: at, last: at };
      open = [...open.filter((outer) => outer.level < level), found];
      headings.push(found);
      list = null;
    }
    if (!open.length || !line) return;
    for (const section of open) section.last = at;
    const label = LABEL.exec(line);
    if (label) {
      list = { kind: label[1]!.toLowerCase() as LabelledList["kind"], section: open.at(-1)!.text, line: at, last: at, picks: [] };
      lists.push(list);
    } else if (PROSE.test(line)) list = null;
    else if (list) {
      list.last = at;
      const pick = list.kind === "picks" && PICK.exec(line);
      if (pick) list.picks.push({ line: at, citekey: pick[1]! });
    }
  });
  return { headings, lists: lists.filter((found) => found.last > found.line) };
}

export type LedgerKeys = ReadonlySet<string> | null;

export const NOT_IN_LEDGER = "Not a parsed paper in your corpus";

// None is missing while the ledger has not been read.
export function missing(citekeys: readonly string[], keys: LedgerKeys): number {
  return keys === null ? 0 : citekeys.filter((citekey) => !keys.has(citekey)).length;
}
