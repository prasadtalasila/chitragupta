import { invertedEffects } from "@codemirror/commands";
import { ensureSyntaxTree } from "@codemirror/language";
import { ChangeSet, type EditorState, type Extension, type Range, RangeSet, RangeValue, StateEffect, StateField, type Text } from "@codemirror/state";
import { EditorView } from "@codemirror/view";

import type { CitedSentence } from "@/api/generated/review/sources";
import { NOT_EMAIL, PANDOC_KEY, stopped } from "@/document/bareCites";
import { fromTouch, mouseRests, pointerMoved } from "@/document/pointer";
import { liveText, texCites } from "@/document/texCites";

import { baseField, offset } from "./tracked";

export interface Cited {
  citekey: string;
  // The key of its Source card; null for a key typed, pasted or changed since the core last placed them.
  card: string | null;
  // Of the visual line under the pointer, when the key is wrapped.
  rect: DOMRect;
}

export interface CiteHandlers {
  point(found: Cited): void;
  leave(): void;
  open(found: Cited): void;
  typed(): void;
}

export interface CiteApi {
  // Where the core found each citekey in the text on disk. `known`: the ledger's keys.
  cite(sentences: readonly CitedSentence[], known: ReadonlySet<string>): void;
  citedAt(x: number, y: number): Cited | null;
  onCite(handlers: CiteHandlers): void;
}

class Place extends RangeValue {
  override startSide = 1;
  override endSide = -1;
  // `at`: where it starts in the text on disk.
  constructor(
    readonly citekey: string,
    readonly card: string,
    readonly at: number,
  ) {
    super();
  }
}

// `doc`: the text on disk the places were found in. `since`: every change to it, which outlives a save, as the places
// of the saved text come only later. `all`: that text is not known, so every key counts as typed.
interface Cites {
  doc: Text;
  places: RangeSet<Place>;
  since: ChangeSet;
  all: boolean;
  known: ReadonlySet<string>;
}

interface Restored {
  doc: Text;
  place: Place;
  from: number;
  to: number;
}

const setCites = StateEffect.define<Cites>();
const restore = StateEffect.define<Restored>({
  map(one, changes) {
    const from = changes.mapPos(one.from, 1);
    const to = changes.mapPos(one.to, -1);
    return from < to ? { ...one, from, to } : undefined;
  },
});

const citesField = StateField.define<Cites>({
  create: (state) => ({ doc: state.doc, places: RangeSet.empty, since: ChangeSet.empty(state.doc.length), all: false, known: new Set() }),
  update(cites, transaction) {
    const set = transaction.effects.find((effect) => effect.is(setCites));
    if (set) return set.value;
    if (cites.all || transaction.state.field(baseField).unknown) return { ...cites, all: true, places: RangeSet.empty };
    if (!transaction.docChanged) return cites;
    // The last effect for a place is the oldest, from before every change that is undone.
    const back = new Map<number, Range<Place>>();
    for (const effect of transaction.effects) {
      if (effect.is(restore) && effect.value.doc === cites.doc) back.set(effect.value.place.at, effect.value.place.range(effect.value.from, effect.value.to));
    }
    const places = cites.places.map(transaction.changes).update({ filter: (_from, _to, place) => !back.has(place.at), add: [...back.values()], sort: true });
    return { ...cites, places, since: cites.since.compose(transaction.changes) };
  },
});

// Mapping alone cannot give back a place whose characters were deleted.
const citesHistory = invertedEffects.of((transaction) => {
  const { doc, places } = transaction.startState.field(citesField);
  const effects: StateEffect<Restored>[] = [];
  transaction.changes.iterChangedRanges((start, end) => places.between(start, end, (from, to, place) => void effects.push(restore.of({ doc, place, from, to }))));
  return effects;
});

const HOLDS = /^-?@?\{?|\}$/g;

function placed(state: EditorState, sentences: readonly CitedSentence[]): RangeSet<Place> {
  const { doc, changes } = state.field(baseField);
  const before = state.field(citesField);
  const onDisk = doc.eq(state.doc);
  const held = new Map<number, { from: number; to: number }>();
  if (before.doc === doc) before.places.between(0, state.doc.length, (from, to, { at }) => void held.set(at, { from, to }));
  const ranges: Range<Place>[] = [];
  for (const { citekey, card, places } of sentences.flatMap((sentence) => sentence.citekeys)) {
    for (const { line, from_col, to_col } of places) {
      const at = offset(doc, line, from_col);
      const end = offset(doc, line, to_col);
      if (doc.sliceString(at, end).replace(HOLDS, "") !== citekey) continue;
      const now = onDisk ? { from: at, to: end } : (held.get(at) ?? { from: changes.mapPos(at, 1), to: changes.mapPos(end, -1) });
      if (now.from < now.to) ranges.push(new Place(citekey, card, at).range(now.from, now.to));
    }
  }
  return RangeSet.of(ranges, true);
}

interface Token {
  citekey: string;
  from: number;
  to: number;
}

const BARE = new RegExp(`${NOT_EMAIL}@(?:(${PANDOC_KEY})|\\{([^{}\\s]+)\\})`, "gu");
// How far back an escape or an ellipsis before an @ is looked for.
const BEFORE = 64;

// Every key written as a citation, in both syntaxes, as the core reads either kind of draft.
function tokensOf(doc: Text, latex: boolean): Token[] {
  const live = liveText(doc.toString(), latex);
  const bare = [...live.matchAll(BARE)].filter(({ index }) => !stopped(live.slice(Math.max(0, index - BEFORE), index)));
  return [...bare.map((found) => ({ citekey: (found[1] ?? found[2])!, from: found.index, to: found.index + found[0].length })), ...texCites(doc, live)];
}

function typed({ since, all }: Cites, { from, to }: Token): boolean {
  let touched = all;
  // Text taken away right beside a key can be what made it one; text added there is not the key's.
  since.iterChangedRanges((oldFrom, oldTo, start, end) => {
    touched ||= oldFrom < oldTo ? start <= to && end >= from : start < to && end > from;
  });
  return touched;
}

const PARSE_MS = 50;

// Not parsed that far in time: taken as inert, so nothing is said of it.
function inert(state: EditorState, { from, to }: Token): boolean {
  const tree = ensureSyntaxTree(state, to, PARSE_MS);
  for (let node = tree?.resolveInner(from, 1) ?? null; node; node = node.parent) if (/code|comment/i.test(node.name)) return true;
  return !tree;
}

// The place must hold the whole key as it is written now: extended or typed against, it is another key.
function cardOf(state: EditorState, token: Token): string | null | undefined {
  const cites = state.field(citesField);
  let card: string | undefined;
  cites.places.between(token.from, token.to, (from, to, place) => {
    if (to === token.to && from <= token.from && token.from - from <= 1 && place.citekey === token.citekey) card = place.card;
  });
  if (card !== undefined) return card;
  return cites.known.has(token.citekey) && typed(cites, token) && !inert(state, token) ? null : undefined;
}

function lineRect(view: EditorView, { from, to }: Token, x: number, y: number): DOMRect | null {
  const range = document.createRange();
  const start = view.domAtPos(from, 1);
  const end = view.domAtPos(to, -1);
  range.setStart(start.node, start.offset);
  range.setEnd(end.node, end.offset);
  const rects = [...range.getClientRects()];
  const hit = rects.find((rect) => x >= rect.left && x < rect.right && y >= rect.top && y < rect.bottom);
  if (!hit) return null;
  const line = rects.filter((rect) => rect.top < hit.bottom && rect.bottom > hit.top);
  const left = Math.min(...line.map((rect) => rect.left));
  const top = Math.min(...line.map((rect) => rect.top));
  return new DOMRect(left, top, Math.max(...line.map((rect) => rect.right)) - left, Math.max(...line.map((rect) => rect.bottom)) - top);
}

// On the editor while the pointer is on a citekey.
const OVER = "data-over-cite";

export function citeEditing(latex: boolean): { extension: Extension; api(view: EditorView): CiteApi } {
  let handlers: CiteHandlers | null = null;
  let over: { citekey: string; from: number; tapped: boolean } | null = null;
  let read: { doc: Text; tokens: Token[] } | null = null;

  function under(view: EditorView, x: number, y: number): { found: Cited; from: number } | null {
    const at = view.posAtCoords({ x, y });
    if (at === null) return null;
    const { doc } = view.state;
    if (read?.doc !== doc) read = { doc, tokens: tokensOf(doc, latex) };
    for (const token of read.tokens) {
      if (token.from > at || token.to < at) continue;
      const card = cardOf(view.state, token);
      const rect = card === undefined ? null : lineRect(view, token, x, y);
      if (rect) return { found: { citekey: token.citekey, card: card!, rect }, from: token.from };
    }
    return null;
  }
  function leave(view: EditorView): void {
    if (over) handlers!.leave();
    over = null;
    view.dom.removeAttribute(OVER);
  }

  const extension = [
    citesField,
    citesHistory,
    EditorView.theme({ [`&[${OVER}] .cm-content`]: { cursor: "pointer" } }),
    EditorView.updateListener.of((update) => {
      if (!update.docChanged) return;
      if (over) over = { ...over, from: update.changes.mapPos(over.from, 1) };
      handlers?.typed();
    }),
    EditorView.domEventHandlers({
      mousemove(event, view) {
        // A held button is a selection being dragged.
        if (!handlers || (event.buttons && !over)) return;
        const here = under(view, event.clientX, event.clientY);
        if (here && over?.from === here.from && over.citekey === here.found.citekey) return;
        if (over?.tapped && mouseRests(event)) return;
        leave(view);
        if (!here || event.buttons || !pointerMoved()) return;
        over = { citekey: here.found.citekey, from: here.from, tapped: fromTouch() };
        view.dom.setAttribute(OVER, "");
        handlers.point(here.found);
      },
      mouseleave(event, view) {
        // The mouse at rest takes nothing from a finger.
        if (!over?.tapped || !mouseRests(event)) leave(view);
      },
      // The browser sends no mousemove for what a scroll takes from under the pointer.
      scroll: (_event, view) => leave(view),
      mousedown(event, view) {
        const here = handlers && event.shiftKey && event.button === 0 ? under(view, event.clientX, event.clientY) : null;
        if (here) handlers!.open(here.found);
        return here !== null;
      },
    }),
  ];
  return {
    extension,
    api: (view) => ({
      cite(sentences, known) {
        const { state } = view;
        const { doc, changes, unknown } = state.field(baseField);
        view.dispatch({ effects: setCites.of({ doc, places: unknown ? RangeSet.empty : placed(state, sentences), since: changes, all: unknown, known }) });
      },
      citedAt: (x, y) => under(view, x, y)?.found ?? null,
      onCite(given) {
        handlers = given;
      },
    }),
  };
}
