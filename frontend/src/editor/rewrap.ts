import type { Text } from "@codemirror/state";

import { proseOf } from "@/cards/rewrite/prose";

export interface Swap {
  from: number;
  to: number;
  insert: string;
}

export interface Rewrapped {
  insert: string;
  breaks: readonly Swap[];
}

// `lead`: the first line's marker and indent, where no line may end. `prefix`: what each later line starts with.
interface Block {
  from: number;
  to: number;
  lead: number;
  prefix: string;
  quoted: boolean;
  width: number;
}

// `depth`: of the block quote it is in.
interface Row {
  kind: "starts" | "alone" | "plain";
  lead: number;
  depth: number;
}

// A break the text has, or a space where it can have one.
interface Gap {
  at: number;
  end: number;
  broken: boolean;
}

// A Roman number and nothing else: pandoc starts no list with "civil." or "mild)".
const ROMAN = "(?=[ivxlcdm])m*(?:c[md]|d?c{0,3})(?:x[cl]|l?x{0,3})(?:i[xv]|v?i{0,3})";
const NUMERAL = `(?:[A-Za-z#]|${ROMAN}|${ROMAN.replace(/[ivxlcdm]/g, (one) => one.toUpperCase())})`;
const QUOTED = /^(?: {0,3}>[ \t]?)+/;
const STARTS = new RegExp(String.raw`^[ \t]*(?:[-*+:~]|\d+[.)]|${NUMERAL}[.)]|\(@?\w*\)|\[\^[^\]]+\]:)[ \t]+(?:\[[ xX]\][ \t]+)?`);
const TEX_STARTS = /^[ \t]*\\item(?![A-Za-z])(?:\[[^\]]*\])?[ \t]*/;
const ALONE = /^[ \t]*(?:$|#{1,6}(?:[ \t]|$)|`{3}|~{3}|:{3}|\$\$|<[A-Za-z/!]|\[[^\]]+\]:|\\(?:begin|end)\{)|(?:^|[ \t])\|(?:[ \t]|$)/;
const TEX_ALONE =
  /^[ \t]*(?:$|%|\$\$|\\[[\]]|\\(?:begin|end|part|chapter|(?:sub){0,2}section|(?:sub)?paragraph|input|include|caption|label)(?![A-Za-z]))|(?<!\\)&|\\\\(?:\[[^\]]*\])?[ \t]*$/;
// In a paragraph or beside it, it makes a heading or a table of it.
const RULE = /^[ \t]*[-=+|:][-=+|: \t]*$/;

// Taken whole, in the order they are read: maths, an escape, code, a comment, a tag, a citation, a link.
const WHOLE =
  /\\\([\s\S]*?\\\)|\\[\s\S]|(`+)(?!`)[\s\S]*?(?<!`)\1(?!`)|\$(?!\s)(?:\\[\s\S]|[^\\$])*?(?<!\s)\$(?!\d)|<!--[\s\S]*?-->|<[A-Za-z/][^<>]*>|@[^\s[\]]+\s+\[[^\]]*\]|!?\[(?:[^[\]]|\[[^\]]*\])*\](?:\((?:[^()]|\([^()]*\))*\)|\[[^\]]*\]|\{[^}]*\})?/g;
// A comment takes its line break along: without it, the next line's words would be commented out.
const TEX_WHOLE =
  /\\\([\s\S]*?\\\)|\\verb\*?([^A-Za-z\s*])[^\n]*?\1|\\(?:[A-Za-z]*(?:cite|ref)[A-Za-z]*|href|url|label|texttt|lstinline)\*?(?:\[(?:[^[\]]|\[[^\]]*\])*\]|\{(?:[^{}]|\{[^{}]*\})*\})+|\\[^A-Za-z]|\$(?:\\[\s\S]|[^\\$])+\$|%[^\n]*(?:\n|$)/g;
// One space alone, or a line break that is no hard one.
const GAP = /(?<=\S) (?=\S)|(?<! {2})\n[ \t]*/g;
const MARKER = new RegExp(String.raw`^(?:(?:[-*+:~|]|#{1,6}|\d+[.)]|${NUMERAL}[.)]|\(@?\w*\)|[-=]+)(?:\s|$)|>|\x60{3}|~{3}|:{3}|\$\$|\[[^\]]+\]:)`);
// Four columns in is code, unless what stands over it is a list item, whose own paragraph it then is.
const INDENTED = /^(?: {4}| {0,3}\t)/;

const size = (text: string) => [...text].length;

export const quoteOf = (line: string) => QUOTED.exec(line)?.[0] ?? "";
export const depthOf = (quote: string) => quote.split(">").length - 1;

function rowOf(text: string, tex: boolean): Row {
  const quote = tex ? "" : quoteOf(text);
  const words = text.slice(quote.length);
  const depth = depthOf(quote);
  const starts = (tex ? TEX_STARTS : STARTS).exec(words);
  if (starts) return { kind: "starts", lead: quote.length + starts[0].length, depth };
  const alone = (tex ? TEX_ALONE : ALONE).test(words);
  return { kind: alone ? "alone" : "plain", lead: text.length - words.trimStart().length, depth };
}

function isCode(doc: Text, first: number): boolean {
  if (!INDENTED.test(doc.line(first).text)) return false;
  let above = first - 1;
  while (above > 0 && (!doc.line(above).text.trim() || INDENTED.test(doc.line(above).text))) above -= 1;
  return above === 0 || !STARTS.test(doc.line(above).text);
}

// The wrapped paragraph holding `from..to`; null where it is of one line, or no prose.
function blockOf(doc: Text, from: number, to: number, tex: boolean): Block | null {
  const { structure } = proseOf(doc.toString(), tex);
  const row = (number: number): Row => {
    const line = doc.line(number);
    const held = rowOf(line.text, tex);
    return structure.some((range) => range.from <= line.to && range.to > line.from) ? { ...held, kind: "alone" } : held;
  };
  let first = doc.lineAt(from).number;
  let last = first;
  const { kind, depth } = row(first);
  if (kind === "alone") return null;
  const joins = (other: Row) => other.kind !== "alone" && other.depth === depth;
  while (first > 1 && row(first).kind === "plain" && joins(row(first - 1))) first -= 1;
  while (last < doc.lines && row(last + 1).kind === "plain" && joins(row(last + 1))) last += 1;
  if (first === last || last < doc.lineAt(to).number || (!tex && isCode(doc, first))) return null;
  if (!tex && [...doc.iterLines(Math.max(first - 1, 1), Math.min(last + 1, doc.lines) + 1)].some((line) => RULE.test(line.replace(QUOTED, "")))) return null;
  const texts = Array.from({ length: last - first + 1 }, (_, index) => doc.line(first + index).text);
  return {
    from: doc.line(first).from,
    to: doc.line(last).to,
    lead: row(first).lead,
    prefix: texts[1]!.slice(0, rowOf(texts[1]!, tex).lead),
    quoted: depth > 0,
    width: Math.max(...texts.map(size)),
  };
}

function gapsOf(text: string, tex: boolean): Gap[] {
  const whole = [...text.matchAll(tex ? TEX_WHOLE : WHOLE)].map((found) => ({ from: found.index, to: found.index + found[0].length }));
  return [...text.matchAll(GAP)]
    .map((found) => ({ at: found.index, end: found.index + found[0].length, broken: found[0] !== " " }))
    .filter(({ at, end }) => !whole.some((one) => one.from <= at && at < one.to) && (tex || !MARKER.test(text.slice(end))));
}

// The changes that wrap `text` at the gaps given, whose own lines go on after `settled`.
function wrapped(text: string, gaps: readonly Gap[], { width, prefix }: Block, settled: number): Swap[] {
  const swaps: Swap[] = [];
  let line = size(text.slice(0, gaps[0]?.at).split("\n").at(-1)!);
  for (const [index, { at, end, broken }] of gaps.entries()) {
    const held = text.slice(end, gaps[index + 1]?.at).split("\n").map(size);
    const breaks = line + 1 + held[0]! > width;
    if (breaks !== broken) swaps.push({ from: at, to: end, insert: breaks ? `\n${prefix}` : " " });
    // From a line break that stays, every later line is as it was.
    if (held.length > 1 || (breaks && broken && at >= settled)) break;
    line = held[0]! + (breaks ? size(prefix) : line + 1);
  }
  return swaps;
}

// `insert` for `from..to`, wrapped at the length its paragraph has, and the spaces and line breaks to exchange from the
// one before it on. Text with line breaks of its own goes in as it is.
export function rewrap(doc: Text, from: number, to: number, insert: string, tex = false): Rewrapped {
  const block = insert.includes("\n") ? null : blockOf(doc, from, to, tex);
  if (!block) return { insert, breaks: [] };
  const start = from - block.from;
  const end = start + insert.length;
  const text = doc.sliceString(block.from, from) + insert + doc.sliceString(to, block.quoted ? doc.lineAt(to).to : block.to);
  let gaps = gapsOf(text, tex).filter(({ at, broken }) => at >= Math.max(broken ? start : start - 1, block.lead));
  // A quote's marker moved into a later sentence would leave the core unable to find its words.
  const after = gaps.findIndex(({ at }) => at >= end);
  if (block.quoted && after >= 0) gaps = gaps.slice(0, after + 1);
  const swaps = wrapped(text, gaps, block, end);
  const inside = (one: Swap) => one.from >= start && one.from < end;
  const shift = (at: number) => (at < start ? block.from : to - end);
  return {
    insert: swaps.filter(inside).reduceRight((held, one) => held.slice(0, one.from - start) + one.insert + held.slice(one.to - start), insert),
    breaks: swaps.filter((one) => !inside(one)).map((one) => ({ from: one.from + shift(one.from), to: one.to + shift(one.from), insert: one.insert })),
  };
}
