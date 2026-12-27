import { invertedEffects } from "@codemirror/commands";
import { type ChangeDesc, ChangeSet, StateEffect, StateField, type Text } from "@codemirror/state";
import type { EditorView } from "@codemirror/view";

import { depthOf, quoteOf, rewrap } from "./rewrap";

// The text last known to equal the file on disk, and every change since: the core's spans are in `doc`, so a card
// is placed there and is edited when a change since touches its sentence. `unknown`: a buffer kept from before,
// whose disk text is not known, so every card is edited until it is saved.
export interface Base {
  doc: Text;
  changes: ChangeSet;
  unknown: boolean;
}

// A cited sentence in the editor now, and the start of its citation's line. `lo` and `hi`: the same with what was
// added at its ends. `was`: its words in the base, `depth` block quotes deep, null when they are not known and it counts
// as edited. `saved`: edited before the base was last set by a save, which only a re-check after that save covers. `on`:
// the words a card put in its place are in force.
interface Tracked {
  from: number;
  to: number;
  lo: number;
  hi: number;
  at: number;
  was: string | null;
  depth: number;
  saved: boolean;
  on: boolean;
}

export interface TrackedRow {
  id: string;
  line: number;
  span: ClaimSpan | null;
  // A card's own words already stand in its place.
  taken?: boolean;
}

// The core's span of the citing sentence: lines from 1, columns from 0 in characters, not UTF-16 units.
export interface ClaimSpan {
  from_line: number;
  from_col: number;
  to_line: number;
  to_col: number;
}

// What a Skeleton card does with its whole paragraph.
export interface ParagraphApi {
  // The span's words now; null for a claim no longer tracked.
  claim(owner: string, id: string): string | null;
  // The cursor alone, this far into the span.
  caretIn(owner: string, id: string, offset: number): void;
  // The paragraph goes with its blank lines, and Undo brings its claim back too.
  dropClaim(owner: string, id: string): void;
}

// Whether the text on disk is unknown, or the base an earlier editor of the same text had.
const setBase = StateEffect.define<boolean | Base>();
const setTracked = StateEffect.define<Map<string, Tracked>>();
interface Range {
  key: string;
  from: number;
  to: number;
  on: boolean;
  lo?: number;
  hi?: number;
}

// A replacement moves its claim onto the new words, where mapping alone would leave it an empty range.
const setRange = StateEffect.define<Range>({
  map: ({ key, from, to, on, lo, hi }, changes) => ({
    key,
    from: changes.mapPos(from, 1),
    to: changes.mapPos(to, -1),
    on,
    ...(lo !== undefined && { lo: changes.mapPos(lo, -1), hi: changes.mapPos(hi!, 1) }),
  }),
});

export const baseField = StateField.define<Base>({
  create: (state) => ({ doc: state.doc, changes: ChangeSet.empty(state.doc.length), unknown: false }),
  update(base, transaction) {
    const set = transaction.effects.find((effect) => effect.is(setBase));
    if (typeof set?.value === "object") return set.value;
    if (set) return { doc: transaction.state.doc, changes: ChangeSet.empty(transaction.state.doc.length), unknown: set.value };
    if (!transaction.docChanged) return base;
    // Words taken out and put back leave a change that would lose every claim read after them.
    const changes = transaction.newDoc.eq(base.doc) ? ChangeSet.empty(base.doc.length) : base.changes.compose(transaction.changes);
    return { ...base, changes };
  },
});

// A line break is a space only where it keeps the sentence in its paragraph: one alone, with the quote marks its own
// first line has. A blank line, a mark more or less, or two spaces before the break, which Markdown keeps, is an edit.
function folded(text: string, depth: number): string {
  return text.replace(/([^\S\n]*)\n([ \t>]*)|[^\S\n]+/g, (_, end?: string, start?: string) =>
    start === undefined || (depthOf(start) === depth && !/ {2}$/.test(end!)) ? " " : `${/ {2}$/.test(end!) ? "  " : ""}\n${start}`,
  );
}

const depthAt = (doc: Text, at: number) => depthOf(quoteOf(doc.lineAt(at).text));

const words = (text: string, depth: number) => folded(text, depth).trim();

function moved(one: Tracked, changes: ChangeDesc): Tracked {
  const from = changes.mapPos(one.from, 1);
  return { ...one, from, to: Math.max(from, changes.mapPos(one.to, -1)), lo: changes.mapPos(one.lo, -1), hi: changes.mapPos(one.hi, 1), at: changes.mapPos(one.at, -1) };
}

// Compared and not remembered, so an edit that is undone is none; nor is space or a line put before or after it, nor
// a line break moved within its paragraph. One whose words were cut and put back by hand has lost its place.
const edited = ({ from, to, lo, hi, was, depth }: Tracked, doc: Text): boolean => was === null || (from === to && was !== "") || words(doc.sliceString(lo, hi), depth) !== was;

export const trackedField = StateField.define<Map<string, Tracked>>({
  create: () => new Map(),
  update(tracked, transaction) {
    const set = transaction.effects.find((effect) => effect.is(setTracked));
    if (set) return set.value;
    let next = tracked;
    if (transaction.docChanged) next = new Map([...next].map(([id, one]) => [id, moved(one, transaction.changes)]));
    for (const effect of transaction.effects) {
      if (!effect.is(setRange)) continue;
      const { key, ...range } = effect.value;
      const one = next.get(key);
      if (one) next = new Map(next).set(key, { ...one, ...range });
    }
    if (transaction.effects.some((effect) => effect.is(setBase) && !effect.value)) {
      const { newDoc } = transaction;
      const based = (one: Tracked): Tracked => {
        const depth = depthAt(newDoc, one.from);
        return { ...one, saved: one.saved || edited(one, newDoc), was: words(newDoc.sliceString(one.lo, one.hi), depth), depth };
      };
      next = new Map([...next].map(([id, one]) => [id, based(one)]));
    }
    return next;
  },
});

// Whether a change takes out an end of the claim's words: mapping cannot find it again when they come back.
function cuts(changes: ChangeDesc, { from, to }: Tracked): boolean {
  let found = false;
  changes.iterChangedRanges((start, end) => (found ||= start < to && end > from && (start <= from || end >= to)));
  return found;
}

// Undo puts each claim back on the words it had, and Redo on the new ones.
export const rangeHistory = invertedEffects.of((transaction) => {
  const moved = new Set(transaction.effects.flatMap((effect) => (effect.is(setRange) ? [effect.value.key] : [])));
  return [...transaction.startState.field(trackedField)]
    .filter(([key, one]) => moved.has(key) || cuts(transaction.changes, one))
    .map(([key, { from, to, lo, hi, on }]) => setRange.of({ key, from, to, lo, hi, on }));
});

export function offset(doc: Text, line: number, column: number): number {
  if (line > doc.lines) return doc.length;
  const found = doc.line(Math.max(line, 1));
  let at = 0;
  let left = column;
  for (const character of found.text) {
    if (left-- <= 0) break;
    at += character.length;
  }
  return found.from + at;
}

// A sentence cut and put back beside another edit is one change with it, which mapping loses it in.
function putBack(base: Base, { from, to }: { from: number; to: number }): { from: number; to: number } | null {
  const text = base.doc.sliceString(from, to);
  let found: { from: number; to: number } | null = null;
  base.changes.iterChanges((fromA, toA, fromB, _, inserted) => {
    const at = fromA <= from && toA >= to ? inserted.toString().indexOf(text) : -1;
    if (at >= 0) found = { from: fromB + at, to: fromB + at + text.length };
  });
  return found;
}

// Placed in the base text, where the core read it, then mapped to the editor now. With no span the core has no
// evidence for the sentence: edited.
function placed(base: Base, row: TrackedRow): Tracked {
  const at = offset(base.doc, row.line, 0);
  const { span } = row;
  const range = span ? { from: offset(base.doc, span.from_line, span.from_col), to: offset(base.doc, span.to_line, span.to_col) } : { from: at, to: base.doc.lineAt(at).to };
  const depth = depthAt(base.doc, range.from);
  const was = base.unknown || !span ? null : words(base.doc.sliceString(range.from, range.to), depth);
  const one = moved({ ...range, lo: range.from, hi: range.to, at, was, depth, saved: false, on: row.taken ?? false }, base.changes);
  const back = one.from === one.to && was ? putBack(base, range) : null;
  return back ? { ...one, ...back, lo: back.from, hi: back.to } : one;
}

export function topOf(view: EditorView, at: number): number {
  const scroller = view.scrollDOM;
  return view.lineBlockAt(at).top + view.documentTop - scroller.getBoundingClientRect().top + scroller.scrollTop;
}

// A paragraph with the blank lines after it, or before it where it is the last: what its going takes along.
function around(doc: Text, from: number, to: number): { from: number; to: number } {
  let next = doc.lineAt(to).number + 1;
  while (next <= doc.lines && !doc.line(next).text.trim()) next++;
  if (next <= doc.lines) return { from, to: doc.line(next).from };
  let last = doc.lineAt(from).number - 1;
  while (last > 0 && !doc.line(last).text.trim()) last--;
  return { from: last > 0 ? Math.min(doc.line(last).to + 1, from) : 0, to: doc.length };
}

// Each card type tracks its own sentences: its rows are keyed `${owner}:${id}`, and tracking them again replaces
// only that owner's.
export function trackedApi(view: EditorView, tex: boolean) {
  const of = (owner: string, id: string) => view.state.field(trackedField).get(`${owner}:${id}`);
  const reads = (one: Tracked | undefined, match: string): one is Tracked => {
    if (!one) return false;
    const depth = depthAt(view.state.doc, one.from);
    return folded(view.state.sliceDoc(one.from, one.to), depth) === folded(match, depth);
  };
  return {
    markBase: (base: boolean | Base) => view.dispatch({ effects: setBase.of(base) }),
    base(): Base | null {
      const held = view.state.field(baseField);
      return held.unknown ? null : held;
    },
    track(owner: string, rows: readonly TrackedRow[]): void {
      const base = view.state.field(baseField);
      const kept = [...view.state.field(trackedField)].filter(([key]) => !key.startsWith(`${owner}:`));
      view.dispatch({ effects: setTracked.of(new Map([...kept, ...rows.map((row) => [`${owner}:${row.id}`, placed(base, row)] as const)])) });
    },
    unsaved(owner: string, id: string): boolean {
      const one = of(owner, id);
      return one !== undefined && edited(one, view.state.doc);
    },
    saved: (owner: string, id: string) => of(owner, id)?.saved ?? false,
    // Null for one no longer tracked.
    holds: (owner: string, id: string): boolean | null => of(owner, id)?.on ?? null,
    placeTracked(owner: string, id: string): { from: number; top: number } {
      const at = of(owner, id)?.at ?? 0;
      return { from: at, top: topOf(view, at) };
    },
    selectClaim(owner: string, id: string): boolean {
      const one = of(owner, id);
      if (!one) return false;
      view.dispatch({ selection: { anchor: one.from, head: one.to }, scrollIntoView: true });
      view.focus();
      return true;
    },
    replaceClaim(owner: string, id: string, match: string, text: string): boolean {
      const one = of(owner, id);
      if (!reads(one, match)) return false;
      const { insert, breaks } = rewrap(view.state.doc, one.from, one.to, text, tex);
      const changes = view.state.changes([{ from: one.from, to: one.to, insert }, ...breaks]);
      const from = changes.mapPos(one.from, -1);
      view.dispatch({ changes, effects: setRange.of({ key: `${owner}:${id}`, from, to: from + insert.length, on: true }) });
      return true;
    },
    claim(owner: string, id: string): string | null {
      const one = of(owner, id);
      return one ? view.state.sliceDoc(one.from, one.to) : null;
    },
    caretIn(owner: string, id: string, offset: number): void {
      view.dispatch({ selection: { anchor: of(owner, id)!.from + offset }, scrollIntoView: true });
      view.focus();
    },
    dropClaim(owner: string, id: string): void {
      const one = of(owner, id)!;
      const { from, to } = around(view.state.doc, one.from, one.to);
      view.dispatch({ changes: { from, to }, effects: setRange.of({ key: `${owner}:${id}`, from, to: from, on: true }) });
    },
    reads: (owner: string, id: string, match: string): boolean => reads(of(owner, id), match),
  };
}
