import type { Item } from "@/agent/reduce";

export type Span = readonly [number, number];

export interface Segment {
  text: string;
  mark: boolean;
  current: boolean;
}

// One pane's marks: each slot's spans (a passage, or a field of an item), and every match in slot order, then offset.
export interface Marks<K> {
  spans: ReadonlyMap<K, readonly Span[]>;
  order: readonly (readonly [K, number])[];
}

let compiled: { key: string; pattern: RegExp | null } = { key: "", pattern: null };

function patternOf(terms: readonly string[]): RegExp | null {
  const words = terms.filter((term) => term !== "");
  const key = words.join("\u0000");
  if (key !== compiled.key || compiled.pattern === null) {
    const escaped = words.map((word) => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    compiled = { key, pattern: words.length ? new RegExp(`(?<![a-z0-9])(?:${escaped.join("|")})(?![a-z0-9])`, "g") : null };
  }
  return compiled.pattern;
}

// The core's rule, retrieval.term_pattern: a term not preceded or followed by [a-z0-9], in lower-cased text.
// tests/fixtures/search_match_cases.json holds the two to each other.
export function matches(text: string, terms: readonly string[]): Span[] {
  const pattern = patternOf(terms);
  const found: Span[] = [];
  if (pattern === null) return found;
  const lower = text.toLowerCase();
  pattern.lastIndex = 0;
  for (let hit = pattern.exec(lower); hit !== null; hit = pattern.exec(lower)) found.push([hit.index, pattern.lastIndex]);
  return found;
}

export function segments(text: string, spans: readonly Span[], current: number | null): Segment[] {
  const found: Segment[] = [];
  let at = 0;
  spans.forEach(([start, end], index) => {
    if (start > at) found.push({ text: text.slice(at, start), mark: false, current: false });
    found.push({ text: text.slice(start, end), mark: true, current: index === current });
    at = end;
  });
  if (at < text.length) found.push({ text: text.slice(at), mark: false, current: false });
  return found;
}

function gather<K, T>(slots: Iterable<readonly [K, T]>, find: (value: T) => readonly Span[]): Marks<K> {
  const spans = new Map<K, readonly Span[]>();
  const order: (readonly [K, number])[] = [];
  for (const [slot, value] of slots) {
    const found = find(value);
    if (!found.length) continue;
    spans.set(slot, found);
    for (let index = 0; index < found.length; index += 1) order.push([slot, index]);
  }
  return { spans, order };
}

export function collect<K>(slots: Iterable<readonly [K, string]>, terms: readonly string[]): Marks<K> {
  return gather(terms.length ? slots : [], (text) => matches(text, terms));
}

// The words a search marks in an item: what the person, the agent and the commands wrote, never the page's own.
export function itemTexts(item: Item): string[] {
  if (item.kind === "prompt" || item.kind === "text") return [item.text];
  if (item.kind === "command") return [item.subject, item.result?.output ?? ""];
  if (item.kind === "refusal") return [item.subject, item.message];
  if (item.kind === "error") return [item.message];
  return [];
}

interface Kept {
  terms: readonly string[];
  lengths: string;
  spans: Span[][];
}

// Memoised per item on its texts' lengths, so a streamed delta matches one item again, not the conversation.
export function itemMarker(find = matches): (items: readonly Item[], terms: readonly string[]) => Marks<string> {
  const kept = new WeakMap<Item, Kept>();
  function spansOf(item: Item, terms: readonly string[]): Span[][] {
    const texts = itemTexts(item);
    const lengths = texts.map((text) => text.length).join(",");
    const earlier = kept.get(item);
    if (earlier?.terms === terms && earlier.lengths === lengths) return earlier.spans;
    const spans = texts.map((text) => find(text, terms));
    kept.set(item, { terms, lengths, spans });
    return spans;
  }
  return (items, terms) => {
    const fields = terms.length ? items.flatMap((item) => spansOf(item, terms).map((spans, field) => [`${item.key}:${field}`, spans] as const)) : [];
    return gather(fields, (spans) => spans);
  };
}
