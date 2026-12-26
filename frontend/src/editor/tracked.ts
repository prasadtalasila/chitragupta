import { invertedEffects } from "@codemirror/commands";
import { ChangeSet, type ChangeDesc, StateEffect, StateField, type Text } from "@codemirror/state";
import type { EditorView } from "@codemirror/view";

// The text last known to equal the file on disk, and every change since: the core's spans are in `doc`, so a card
// is placed there and is edited when a change since touches its sentence. `unknown`: a buffer kept from before,
// whose disk text is not known, so every card is edited until it is saved.
interface Base {
  doc: Text;
  changes: ChangeSet;
  unknown: boolean;
}

// A cited sentence in the editor now, and the start of its citation's line. `lo` and `hi`: the same with what was
// added at its ends. `was`: its words in the base, null when they are not known and it counts as edited. `saved`:
// edited before the base was last set by a save, which only a re-check after that save covers. `on`: the words a card
// put in its place are in force.
interface Tracked {
  from: number;
  to: number;
  lo: number;
  hi: number;
  at: number;
  was: string | null;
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

const setBase = StateEffect.define<boolean>();
const setTracked = StateEffect.define<Map<string, Tracked>>();
// A replacement moves its claim onto the new words, where mapping alone would leave it an empty range.
const setRange = StateEffect.define<{ key: string; from: number; to: number; on: boolean }>({
  map: ({ key, from, to, on }, changes) => ({ key, from: changes.mapPos(from, 1), to: changes.mapPos(to, -1), on }),
});

export const baseField = StateField.define<Base>({
  create: (state) => ({ doc: state.doc, changes: ChangeSet.empty(state.doc.length), unknown: false }),
  update(base, transaction) {
    const set = transaction.effects.find((effect) => effect.is(setBase));
    if (set) return { doc: transaction.state.doc, changes: ChangeSet.empty(transaction.state.doc.length), unknown: set.value };
    return transaction.docChanged ? { ...base, changes: base.changes.compose(transaction.changes) } : base;
  },
});

function moved(one: Tracked, changes: ChangeDesc): Tracked {
  const from = changes.mapPos(one.from, 1);
  return { ...one, from, to: Math.max(from, changes.mapPos(one.to, -1)), lo: changes.mapPos(one.lo, -1), hi: changes.mapPos(one.hi, 1), at: changes.mapPos(one.at, -1) };
}

// Compared and not remembered, so an edit that is undone is none; nor is space or a line put before or after it.
const edited = ({ lo, hi, was }: Tracked, doc: Text): boolean => was === null || doc.sliceString(lo, hi).trim() !== was.trim();

export const trackedField = StateField.define<Map<string, Tracked>>({
  create: () => new Map(),
  update(tracked, transaction) {
    const set = transaction.effects.find((effect) => effect.is(setTracked));
    if (set) return set.value;
    let next = tracked;
    if (transaction.docChanged) next = new Map([...next].map(([id, one]) => [id, moved(one, transaction.changes)]));
    for (const effect of transaction.effects) {
      const one = effect.is(setRange) && next.get(effect.value.key);
      if (one) next = new Map(next).set(effect.value.key, { ...one, from: effect.value.from, to: effect.value.to, on: effect.value.on });
    }
    if (transaction.effects.some((effect) => effect.is(setBase) && !effect.value)) {
      const { newDoc } = transaction;
      next = new Map([...next].map(([id, one]) => [id, { ...one, saved: one.saved || edited(one, newDoc), was: newDoc.sliceString(one.lo, one.hi) }]));
    }
    return next;
  },
});

// Undo puts the claim back on the words it had, and Redo on the new ones.
export const rangeHistory = invertedEffects.of((transaction) =>
  transaction.effects.flatMap((effect) => {
    const one = effect.is(setRange) && transaction.startState.field(trackedField).get(effect.value.key);
    return one ? [setRange.of({ key: effect.value.key, from: one.from, to: one.to, on: one.on })] : [];
  }),
);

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

// Placed in the base text, where the core read it, then mapped to the editor now. With no span the core has no
// evidence for the sentence: edited.
function placed(base: Base, row: TrackedRow): Tracked {
  const at = offset(base.doc, row.line, 0);
  const { span } = row;
  const range = span ? { from: offset(base.doc, span.from_line, span.from_col), to: offset(base.doc, span.to_line, span.to_col) } : { from: at, to: base.doc.lineAt(at).to };
  const was = base.unknown || !span ? null : base.doc.sliceString(range.from, range.to);
  return moved({ ...range, lo: range.from, hi: range.to, at, was, saved: false, on: row.taken ?? false }, base.changes);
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
export function trackedApi(view: EditorView) {
  const of = (owner: string, id: string) => view.state.field(trackedField).get(`${owner}:${id}`);
  return {
    markBase: (unknown: boolean) => view.dispatch({ effects: setBase.of(unknown) }),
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
      if (!one || view.state.sliceDoc(one.from, one.to) !== match) return false;
      const range = setRange.of({ key: `${owner}:${id}`, from: one.from, to: one.from + text.length, on: true });
      view.dispatch({ changes: { from: one.from, to: one.to, insert: text }, effects: range });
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
    reads(owner: string, id: string, match: string): boolean {
      const one = of(owner, id);
      return one !== undefined && view.state.sliceDoc(one.from, one.to) === match;
    },
  };
}
