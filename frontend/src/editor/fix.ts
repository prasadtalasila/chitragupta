export interface Change {
  from: number;
  to: number;
  insert: string;
}

// Mirrors chitragupta/core/draft/style_fix.py::apply_fix, which the CLI's fix runs: a change to one must be made to
// the other, and tests/editor-style-text.test.ts repeats the core's cases.
const NOT_A_SENTENCE_START = /[\p{L}\p{N}_,;]$/u;

function firstOf(text: string): string {
  return [...text.slice(0, 2)][0] ?? "";
}

function isUpper(char: string): boolean {
  return char.toUpperCase() === char && char.toLowerCase() !== char;
}

export function fixChanges(doc: string, from: number, to: number, match: string, replacement: string | null): Change[] {
  if (replacement !== null) {
    const first = firstOf(replacement);
    const insert = isUpper(firstOf(match)) ? first.toUpperCase() + replacement.slice(first.length) : replacement;
    return [{ from, to, insert }];
  }
  const began = isUpper(firstOf(match)) && !NOT_A_SENTENCE_START.test(doc.slice(0, from).trimEnd());
  let [start, end] = [from, to];
  if (doc[end] === " ") end += 1;
  else if (start && doc[start - 1] === " ") start -= 1;
  const changes = [{ from: start, to: end, insert: "" }];
  let at = end;
  while (doc[at] === " " || doc[at] === "\t") at += 1;
  const next = firstOf(doc.slice(at));
  if (began && next.toUpperCase() !== next) changes.push({ from: at, to: at + next.length, insert: next.toUpperCase() });
  return changes;
}
