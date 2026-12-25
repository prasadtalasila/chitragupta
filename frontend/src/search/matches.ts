export type Span = readonly [number, number];

export interface Segment {
  text: string;
  mark: boolean;
  current: boolean;
}

// Each slot's spans, and every match in slot order, then offset.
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

// İ is the one letter whose lower case is longer than it: kept as it is, so an offset in the lower-cased text is
// the same offset in the text, as the core keeps it.
function lowered(text: string): string {
  return text.replace(/[^\u0130]+/g, (run) => run.toLowerCase());
}

// The core's rule, retrieval.term_pattern: a term not preceded or followed by [a-z0-9], in lower-cased text.
// tests/fixtures/search_match_cases.json holds the two to each other.
export function matches(text: string, terms: readonly string[]): Span[] {
  const pattern = patternOf(terms);
  const found: Span[] = [];
  if (pattern === null) return found;
  const lower = lowered(text);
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

export function collect<K>(slots: Iterable<readonly [K, string]>, terms: readonly string[]): Marks<K> {
  const spans = new Map<K, readonly Span[]>();
  const order: (readonly [K, number])[] = [];
  for (const [slot, text] of slots) {
    const found = matches(text, terms);
    if (!found.length) continue;
    spans.set(slot, found);
    for (let index = 0; index < found.length; index += 1) order.push([slot, index]);
  }
  return { spans, order };
}
