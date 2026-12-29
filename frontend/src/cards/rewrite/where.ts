import type { ClaimSpan } from "@/editor/tracked";

import { type Prose, proseOf, type Range } from "./prose";

// `feedback/rewrite_place.py`'s own sentences, in its order. tests/fixtures/rewrite_place_cases.json holds both sides to it.
const NOTHING = "Select some words first.";
const STRUCTURE = "Headings, tables, equations and code cannot be rewritten here.";
const QUOTATION = "A block quotation cannot be rewritten here.";
const ONE_PARAGRAPH = "Select words within one paragraph.";

// `core/review/_blocks.py`: what opens a block, stands alone as one, or is no plain paragraph.
// `core/markup/structure.py`: a `#` heading starts its line, and a LaTeX one may have a short title.
const TEX_HEADING = String.raw`\s*\\(?:chapter|(?:sub){0,2}section|paragraph)\*?\s*(?:\[(?:[^\]{}]|\{[^{}]*\})*\]\s*)?\{`;
const OPENS = new RegExp(String.raw`^(?:\s*(?:\||[-*+]\s|\d+[.)]\s|\\item\b|\\(?:begin|end)\{)|#{1,6}[ \t]|${TEX_HEADING})`);
const ALONE = new RegExp(String.raw`^(?:\s*\||#{1,6}[ \t]|${TEX_HEADING})|\\\\\s*$`);
const TEX_STRUCTURE = /\\(?:begin|end)\{[^}]*\}|\\(?:top|mid|bottom)rule|\\hline|\\cline\{[^}]*\}/;
const ITEM = /^\s*(?:(?:[-*+]|\d+[.)])\s+|\\item)/;
const UNDERLINE = /^\s*(?:=+|-+)\s*$/;
const QUOTED = /^\s*(?:(?:[-*+]|\d+[.)])\s+)*>/;
const MARKER = /^\s*(?:(?:[-*+]|\d+[.)])\s+|\\item\b\s*)?/;

const BRACKETED = /\[[^[\]]*@[^[\]]*\]/g;
const BARE = /(?<![\p{L}\p{N}.\\])-?@[\p{L}\p{N}_*{][\p{L}\p{N}_:.#$%&+?<>~/}-]*/gu;
const TEX_CITE = /\\[A-Za-z]*[Cc]ite[A-Za-z]*(?:[ \t]*(?:\n[ \t]*)?\*)?(?:[ \t]*(?:\n[ \t]*)?\[[^\]]*\])*[ \t]*(?:\n[ \t]*)?(?:(?:\[[^\]]*\]){0,2}\{[^}]+\})+/g;
const WORD = /[\p{L}\p{N}_]/u;

interface Block extends Range {
  rows: string[];
}

function blocksOf(text: string): Block[] {
  const found: Block[] = [];
  let open: Block | null = null;
  let at = 0;
  for (const row of text.split("\n")) {
    const to = at + row.length;
    if (!row.trim() || OPENS.test(row)) open = null;
    if (open) Object.assign(open, { to, rows: [...open.rows, row] });
    else if (row.trim()) found.push((open = { from: at, to, rows: [row] }));
    if (ALONE.test(row)) open = null;
    at = to + 1;
  }
  return found;
}

function plain({ rows }: Block): boolean {
  if (rows.slice(1).some((row) => UNDERLINE.test(row))) return false;
  return ITEM.test(rows[0]!) || !rows.some((row) => ALONE.test(row) || TEX_STRUCTURE.test(row));
}

function inOneParagraph({ from, to }: Range, blocks: readonly Block[], { structure, read }: Prose): boolean {
  if (structure.some((held) => from < held.to && held.from < to) || !read.slice(from, to).trim()) return false;
  const block = blocks.find((held) => held.from <= from && to <= held.to);
  return block !== undefined && plain(block);
}

// Why the selected words cannot be rewritten, said at once. The server has the last word, and alone knows a sentence
// the draft repeats or one too long.
export function cannotRewrite(text: string, from: number, to: number, tex: boolean): string | null {
  const words = text.slice(from, to);
  const chosen = { from: from + words.length - words.trimStart().length, to: to - words.length + words.trimEnd().length };
  if (chosen.from >= chosen.to) return NOTHING;
  const prose = proseOf(text, tex);
  const blocks = blocksOf(text);
  const touched = blocks.filter((block) => block.from < chosen.to && chosen.from < block.to);
  const single = inOneParagraph(chosen, blocks, prose);
  const each = () => touched.every((block) => inOneParagraph({ from: Math.max(block.from, chosen.from), to: Math.min(block.to, chosen.to) }, blocks, prose));
  if (!single && !(touched.length > 1 && each())) return STRUCTURE;
  if (!tex && touched.some((block) => block.rows.some((row) => QUOTED.test(row)))) return QUOTATION;
  if (!single) return ONE_PARAGRAPH;
  return touched[0]!.from + MARKER.exec(touched[0]!.rows[0]!)![0].length >= chosen.to ? NOTHING : null;
}

// Columns count characters, as the core's do, and not the editor's UTF-16 units.
export function spanOf(text: string, from: number, to: number): ClaimSpan {
  const place = (at: number) => {
    const rows = text.slice(0, at).split("\n");
    return { line: rows.length, column: [...rows.at(-1)!].length };
  };
  const [start, end] = [place(from), place(to)];
  return { from_line: start.line, from_col: start.column, to_line: end.line, to_col: end.column };
}

// The server's own count: citations are not words.
export function wordsIn(text: string): number {
  const spoken = [BRACKETED, BARE, TEX_CITE].reduce((held, pattern) => held.replace(pattern, " "), text);
  return spoken.split(/\s+/).filter((word) => WORD.test(word)).length;
}
