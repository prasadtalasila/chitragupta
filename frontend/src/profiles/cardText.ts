// A reader card's text, read and changed where it stands: a line no edit touches keeps every byte, its line end and
// a byte-order mark included. Lines are counted and a new term placed as chitragupta/core/profile/_card.py does.

export type List = "free" | "remind" | "explain";

export const LIST_HEADINGS: Readonly<Record<List, string>> = { free: "Use freely", remind: "Remind in one clause", explain: "Explain at first use" };

const HEADINGS: readonly string[] = ["Reader", ...Object.values(LIST_HEADINGS), "Say which meaning is intended", "Start from", "Wrong beliefs", "By chapter"];
const BOM = "\ufeff";

export interface CardSection {
  heading: string;
  // From 1, the last line included.
  line: number;
  end: number;
}

export interface CardTerm {
  term: string;
  group: string | null;
}

const markOf = (text: string): string => (text.startsWith(BOM) ? BOM : "");
const endOf = (text: string): string => (text.includes("\r\n") ? "\r\n" : "\n");
const bare = (row: string): string => (row.endsWith("\r") ? row.slice(0, -1) : row);
const linesOf = (text: string): string[] => text.slice(markOf(text).length).split("\n").map(bare);

function headingOf(line: string): string | null {
  return line.startsWith("## ") ? line.slice(3).trim() : null;
}

export function sectionsOf(text: string): CardSection[] {
  const lines = linesOf(text);
  const found: CardSection[] = [];
  lines.forEach((line, index) => {
    const heading = headingOf(line);
    if (heading === null) return;
    if (found.length) found.at(-1)!.end = index;
    found.push({ heading, line: index + 1, end: lines.length });
  });
  return found;
}

// The rows under a heading, by their index in the text; none where the card has no such section.
function rowsUnder(text: string, heading: string): { at: number; line: string }[] {
  const section = sectionsOf(text).find((found) => found.heading === heading);
  if (!section) return [];
  return linesOf(text).slice(section.line, section.end).map((line, index) => ({ at: section.line + index, line }));
}

function insert(text: string, at: number, block: readonly string[]): string {
  const rows = text.split("\n");
  const end = endOf(text) === "\r\n" ? "\r" : "";
  const added = block.map((row) => row + end);
  if (at === rows.length) {
    rows[at - 1] = bare(rows[at - 1]!) + end;
    added.push(bare(added.pop()!));
  }
  rows.splice(at, 0, ...added);
  return rows.join("\n");
}

function drop(text: string, at: number, count = 1): string {
  const rows = text.split("\n");
  rows.splice(at, count);
  // The line end before a last line that went belonged to the two of them.
  if (at === rows.length) rows.push(bare(rows.pop()!));
  return rows.join("\n");
}

// Under the heading's last line that is not blank, or in a new section in the order of HEADINGS.
function append(text: string, heading: string, added: readonly string[]): string {
  const lines = linesOf(text);
  const section = sectionsOf(text).find((found) => found.heading === heading);
  if (section) {
    const last = rowsUnder(text, heading).findLast((row) => row.line.trim());
    return insert(text, last ? last.at + 1 : section.line, added);
  }
  const block = [`## ${heading}`, ...added];
  const after = HEADINGS.slice(HEADINGS.indexOf(heading) + 1);
  const next = lines.findIndex((line) => after.includes(headingOf(line) ?? ""));
  if (next === -1) return insert(text, lines.findLastIndex((line) => line.trim()) + 1, ["", ...block]);
  return insert(text, next, [...(next && lines[next - 1]!.trim() ? [""] : []), ...block, ""]);
}

function pointOf(line: string): string | null {
  const text = line.trim();
  return text.startsWith("- ") ? text.slice(2).trim() : null;
}

const pointsUnder = (text: string, heading: string) => rowsUnder(text, heading).flatMap(({ at, line }) => (pointOf(line) ? [{ at, point: pointOf(line)! }] : []));

// Python's casefold as far as JavaScript has it: by way of the capitals, which join ß with ss and ς with σ.
export function termKey(term: string): string {
  return [...term.trim().replace(/\s+/g, " ").toUpperCase()].map((letter) => letter.toLowerCase()).join("");
}

export function termsOf(text: string, list: List): CardTerm[] {
  const found: CardTerm[] = [];
  let group: string | null = null;
  for (const { line } of rowsUnder(text, LIST_HEADINGS[list])) {
    const term = pointOf(line);
    if (line.trim().startsWith("###")) group = line.trim().slice(4).trim() || null;
    else if (term) found.push({ term, group });
  }
  return found;
}

// The list that already holds the term, in any letters.
export function whereIs(text: string, term: string): List | null {
  return (Object.keys(LIST_HEADINGS) as List[]).find((list) => termsOf(text, list).some((found) => termKey(found.term) === termKey(term))) ?? null;
}

export function addTerm(text: string, list: List, term: string): string {
  if (termsOf(text, list).some((found) => termKey(found.term) === termKey(term))) return text;
  return append(text, LIST_HEADINGS[list], [`- ${term.trim().replace(/\s+/g, " ")}`]);
}

export function removeTerm(text: string, list: List, term: string): string {
  const row = pointsUnder(text, LIST_HEADINGS[list]).find((found) => termKey(found.point) === termKey(term));
  return row ? drop(text, row.at) : text;
}

// How many lines two texts share at their start, and at their end after those.
function shared(was: readonly string[], now: readonly string[]): [head: number, tail: number] {
  const most = Math.min(was.length, now.length);
  let head = 0;
  while (head < most && was[head] === now[head]) head += 1;
  let tail = 0;
  while (tail < most - head && was.at(-1 - tail) === now.at(-1 - tail)) tail += 1;
  return [head, tail];
}

// `typed`: `was` as a text box gives it back, where every line end is a newline.
function retyped(was: string, typed: string, end: string): string {
  const parts = was.split(/(\r\n|\r|\n)/);
  const [lines, ends] = [0, 1].map((from) => parts.filter((_, index) => index % 2 === from)) as [string[], string[]];
  const now = typed.split("\n");
  const [head, tail] = shared(lines, now);
  const kept = (index: number) => (index < head ? ends[index] : index >= now.length - tail ? ends[index - now.length + lines.length] : undefined);
  return now.map((line, index) => (index === now.length - 1 ? line : line + (kept(index) ?? end))).join("");
}

const oneEnd = (text: string): string => text.replace(/\r\n?/g, "\n");

export function toMarkdown(text: string): string {
  return oneEnd(text.slice(markOf(text).length));
}

export function fromMarkdown(text: string, typed: string): string {
  const mark = markOf(text);
  return mark + retyped(text.slice(mark.length), typed.slice(markOf(typed).length), endOf(text));
}

function trimmed<T>(rows: readonly T[], line: (row: T) => string): T[] {
  const last = rows.findLastIndex((row) => line(row).trim());
  const first = rows.findIndex((row) => line(row).trim());
  return first === -1 ? [] : rows.slice(first, last + 1);
}

const wordsUnder = (text: string, heading: string) => trimmed(rowsUnder(text, heading), (row) => row.line);

export function proseOf(text: string, heading: string): string {
  return oneEnd(wordsUnder(text, heading).map((row) => row.line).join("\n"));
}

export function setSection(text: string, heading: string, body: string): string {
  // A space before it keeps a typed line from opening a section.
  const typed = trimmed(body.split("\n"), (line) => line).map((line) => (headingOf(line) === null ? line : ` ${line}`));
  const words = wordsUnder(text, heading);
  if (!words.length) {
    if (!typed.length) return text;
    const section = sectionsOf(text).find((found) => found.heading === heading);
    return section ? insert(text, section.line, typed) : append(text, heading, typed);
  }
  const from = words[0]!.at;
  if (!typed.length) return drop(text, from, words.length);
  const rows = text.split("\n");
  const was = rows.slice(from, from + words.length).join("\n");
  const last = was.endsWith("\r") ? "\r" : "";
  rows.splice(from, words.length, retyped(was.slice(0, was.length - last.length), typed.join("\n"), endOf(text)) + last);
  return rows.join("\n");
}

export function itemsOf(text: string, heading: string): string[] {
  return pointsUnder(text, heading).map((found) => found.point);
}

// `typed`: one point a line. Only the lines of the points that changed are written.
export function setItems(text: string, heading: string, typed: string): string {
  const points = pointsUnder(text, heading);
  const now = typed.split("\n").map((line) => line.trim()).filter(Boolean);
  const [head, tail] = shared(points.map((found) => found.point), now);
  const added = now.slice(head, now.length - tail).map((line) => `- ${line.replace(/^-\s+/, "")}`);
  const gone = points.slice(head, points.length - tail);
  const at = gone[0]?.at ?? (head ? points[head - 1]!.at + 1 : points[0]?.at);
  const left = gone.reduceRight((rest, found) => drop(rest, found.at), text);
  if (!added.length) return left;
  return at === undefined ? append(left, heading, added) : insert(left, at, added);
}

function titleRow(text: string): number {
  const lines = linesOf(text);
  const first = lines.findIndex((line) => line.trim());
  return first !== -1 && /^#(\s|$)/.test(lines[first]!.trim()) ? first : -1;
}

export function titleOf(text: string): string {
  return linesOf(text)[titleRow(text)]?.trim().slice(1).trim() ?? "";
}

export function setTitle(text: string, title: string): string {
  const [mark, at] = [markOf(text), titleRow(text)];
  const line = `# ${title.trim()}`.trimEnd();
  if (at === -1) return mark + line + endOf(text).repeat(2) + text.slice(mark.length);
  const rows = text.split("\n");
  rows[at] = (at ? "" : mark) + line + (rows[at]!.endsWith("\r") ? "\r" : "");
  return rows.join("\n");
}
