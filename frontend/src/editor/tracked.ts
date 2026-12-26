import { invertedEffects } from "@codemirror/commands";
import { ChangeSet, StateEffect, StateField, type Text } from "@codemirror/state";
import type { EditorView } from "@codemirror/view";

import { depthOf, quoteOf, rewrap } from "./rewrap";

// The text last known to equal the file on disk, and every change since: the core's spans are in `doc`, so a card
// is placed there and is edited when a change since touches its sentence. `unknown`: a buffer kept from before,
// whose disk text is not known, so every card is edited until it is saved.
interface Base {
  doc: Text;
  changes: ChangeSet;
  unknown: boolean;
}

// A cited sentence in the editor now, and the start of its citation's line. `unsaved`: touched since the base;
// `saved`: touched before the base was last set by a save, which only a re-check after that save covers.
interface Tracked {
  from: number;
  to: number;
  at: number;
  unsaved: boolean;
  saved: boolean;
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
const setRange = StateEffect.define<{ key: string; from: number; to: number }>({
  map: ({ key, from, to }, changes) => ({ key, from: changes.mapPos(from, 1), to: changes.mapPos(to, -1) }),
});

export const baseField = StateField.define<Base>({
  create: (state) => ({ doc: state.doc, changes: ChangeSet.empty(state.doc.length), unknown: false }),
  update(base, transaction) {
    const set = transaction.effects.find((effect) => effect.is(setBase));
    if (set) return { doc: transaction.state.doc, changes: ChangeSet.empty(transaction.state.doc.length), unknown: set.value };
    return transaction.docChanged ? { ...base, changes: base.changes.compose(transaction.changes) } : base;
  },
});

// A line break is a space only where it keeps the sentence in its paragraph: one alone, with the quote marks its own
// first line has. A blank line, or a mark more or less, is an edit.
function folded(text: string, depth: number): string {
  return text.replace(/[^\S\n]*\n([ \t>]*)|[^\S\n]+/g, (_, start?: string) => (start === undefined || depthOf(start) === depth ? " " : `\n${start}`));
}

const depthAt = (doc: Text, at: number) => depthOf(quoteOf(doc.lineAt(at).text));

// `next`: where the sentence is in `after`.
function edited(one: Tracked, next: { from: number; to: number }, changes: ChangeSet, before: Text, after: Text): boolean {
  const depth = depthAt(before, one.from);
  const spaces = (text: string) => folded(text, depth) === " ";
  let touched = false;
  let found = false;
  changes.iterChanges((start, end, _from, _to, insert) => {
    if (start > one.to || end < one.from) return;
    touched = true;
    found ||= !(spaces(before.sliceString(start, end)) && spaces(insert.toString()));
  }, true);
  // Two spaces, one of them made a line break beside another, part the paragraph too.
  return found || (touched && folded(before.sliceString(one.from, one.to), depth) !== folded(after.sliceString(next.from, next.to), depthAt(after, next.from)));
}

function moved(one: Tracked, changes: ChangeSet, before: Text, after: Text): Tracked {
  const from = changes.mapPos(one.from, 1);
  const to = Math.max(from, changes.mapPos(one.to, -1));
  const unsaved = one.unsaved || edited(one, { from, to }, changes, before, after);
  return { ...one, from, to, at: changes.mapPos(one.at, -1), unsaved };
}

export const trackedField = StateField.define<Map<string, Tracked>>({
  create: () => new Map(),
  update(tracked, transaction) {
    const set = transaction.effects.find((effect) => effect.is(setTracked));
    if (set) return set.value;
    let next = tracked;
    if (transaction.docChanged) next = new Map([...next].map(([id, one]) => [id, moved(one, transaction.changes, transaction.startState.doc, transaction.newDoc)]));
    for (const effect of transaction.effects) {
      const one = effect.is(setRange) && next.get(effect.value.key);
      if (one) next = new Map(next).set(effect.value.key, { ...one, from: effect.value.from, to: effect.value.to });
    }
    if (transaction.effects.some((effect) => effect.is(setBase) && !effect.value)) {
      next = new Map([...next].map(([id, one]) => [id, { ...one, saved: one.saved || one.unsaved, unsaved: false }]));
    }
    return next;
  },
});

// Undo puts the claim back on the words it had, and Redo on the new ones.
export const rangeHistory = invertedEffects.of((transaction) =>
  transaction.effects.flatMap((effect) => {
    const one = effect.is(setRange) && transaction.startState.field(trackedField).get(effect.value.key);
    return one ? [setRange.of({ key: effect.value.key, from: one.from, to: one.to })] : [];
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
function placed(base: Base, now: Text, row: { line: number; span: ClaimSpan | null }): Tracked {
  const at = offset(base.doc, row.line, 0);
  const { span } = row;
  const range = span ? { from: offset(base.doc, span.from_line, span.from_col), to: offset(base.doc, span.to_line, span.to_col) } : { from: at, to: base.doc.lineAt(at).to };
  return moved({ ...range, at, unsaved: base.unknown || !span, saved: false }, base.changes, base.doc, now);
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
    markBase: (unknown: boolean) => view.dispatch({ effects: setBase.of(unknown) }),
    track(owner: string, rows: readonly { id: string; line: number; span: ClaimSpan | null }[]): void {
      const base = view.state.field(baseField);
      const kept = [...view.state.field(trackedField)].filter(([key]) => !key.startsWith(`${owner}:`));
      view.dispatch({ effects: setTracked.of(new Map([...kept, ...rows.map((row) => [`${owner}:${row.id}`, placed(base, view.state.doc, row)] as const)])) });
    },
    unsaved: (owner: string, id: string) => of(owner, id)?.unsaved ?? false,
    saved: (owner: string, id: string) => of(owner, id)?.saved ?? false,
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
      view.dispatch({ changes, effects: setRange.of({ key: `${owner}:${id}`, from, to: from + insert.length }) });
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
      view.dispatch({ changes: { from, to }, effects: setRange.of({ key: `${owner}:${id}`, from, to: from }) });
    },
    reads: (owner: string, id: string, match: string): boolean => reads(of(owner, id), match),
  };
}
