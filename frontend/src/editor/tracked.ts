import { ChangeSet, type ChangeDesc, StateEffect, StateField, type Text } from "@codemirror/state";
import type { EditorView } from "@codemirror/view";

// The text last known to equal the file on disk, and every change since: what the core checked is `doc`, so a card
// is placed by its lines there and is edited when a change since touches its paragraph. `unknown`: a buffer kept
// from before, whose disk text is not known, so every card is edited until it is saved.
interface Base {
  doc: Text;
  changes: ChangeSet;
  unknown: boolean;
}

// A cited sentence's paragraph in the editor now. `unsaved`: touched since the base; `saved`: touched before the
// base was last set by a save, which only a re-check after that save covers.
interface Tracked {
  from: number;
  to: number;
  at: number;
  unsaved: boolean;
  saved: boolean;
}

const setBase = StateEffect.define<boolean>();
const setTracked = StateEffect.define<Map<string, Tracked>>();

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
  const unsaved = one.unsaved || changes.touchesRange(one.from, one.to) !== false;
  return { ...one, from, to: Math.max(from, changes.mapPos(one.to, -1)), at: changes.mapPos(one.at, -1), unsaved };
}

export const trackedField = StateField.define<Map<string, Tracked>>({
  create: () => new Map(),
  update(tracked, transaction) {
    const set = transaction.effects.find((effect) => effect.is(setTracked));
    if (set) return set.value;
    let next = tracked;
    if (transaction.docChanged) next = new Map([...next].map(([id, one]) => [id, moved(one, transaction.changes)]));
    if (transaction.effects.some((effect) => effect.is(setBase) && !effect.value)) {
      next = new Map([...next].map(([id, one]) => [id, { ...one, saved: one.saved || one.unsaved, unsaved: false }]));
    }
    return next;
  },
});

function paragraph(doc: Text, line: number): { from: number; to: number; at: number } {
  const at = Math.min(Math.max(line, 1), doc.lines);
  let first = at;
  while (first > 1 && doc.line(first - 1).text.trim()) first--;
  let last = at;
  while (last < doc.lines && doc.line(last + 1).text.trim()) last++;
  return { from: doc.line(first).from, to: doc.line(last).to, at: doc.line(at).from };
}

// A citation between two words, as Markdown or LaTeX writes it: the claim the core matched has it taken out. No
// alternative starts where another does, so a failed match fails in linear time.
const GAP = String.raw`(?:[^\p{L}\p{N}[\\]|\[[^\]]*\]|\\[A-Za-z]+\*?(?:\[[^\]]*\])*\{[^}]*\})`;

// Every place `claim`'s words run, in order, in `text`: to its closing punctuation when the claim ends with one,
// else to the end of its last word.
export function claimsIn(text: string, claim: string): { from: number; to: number }[] {
  const words = claim.match(/[\p{L}\p{N}]+/gu);
  if (!words) return [];
  const end = /[.!?]\s*$/.test(claim) ? `${GAP}*?[.!?]` : "(?![\\p{L}\\p{N}])";
  const pattern = new RegExp(`(?<![\\p{L}\\p{N}])${words.join(`${GAP}*`)}${end}`, "gu");
  return [...text.matchAll(pattern)].map((found) => ({ from: found.index, to: found.index + found[0].length }));
}

export function topOf(view: EditorView, at: number): number {
  const scroller = view.scrollDOM;
  return view.lineBlockAt(at).top + view.documentTop - scroller.getBoundingClientRect().top + scroller.scrollTop;
}

// Placed in the base text, where the core read it, then mapped to the editor now; a claim not where the core
// said it is reads as edited.
function placed(base: Base, row: { line: number; claim: string }): Tracked {
  const at = paragraph(base.doc, row.line);
  const found = claimsIn(base.doc.sliceString(at.from, at.to), row.claim).length > 0;
  return moved({ ...at, unsaved: base.unknown || !found, saved: false }, base.changes);
}

export function trackedApi(view: EditorView) {
  const of = (id: string) => view.state.field(trackedField).get(id);
  return {
    markBase: (unknown: boolean) => view.dispatch({ effects: setBase.of(unknown) }),
    track(rows: readonly { id: string; line: number; claim: string }[]): void {
      const base = view.state.field(baseField);
      view.dispatch({ effects: setTracked.of(new Map(rows.map((row) => [row.id, placed(base, row)]))) });
    },
    unsaved: (id: string) => of(id)?.unsaved ?? false,
    saved: (id: string) => of(id)?.saved ?? false,
    placeTracked(id: string): { from: number; top: number } {
      const at = of(id)?.at ?? 0;
      return { from: at, top: topOf(view, at) };
    },
    selectClaim(id: string, claim: string): void {
      const one = of(id)!;
      const found = claimsIn(view.state.sliceDoc(one.from, one.to), claim).find((range) => one.from + range.to >= one.at);
      const range = found ? { anchor: one.from + found.from, head: one.from + found.to } : { anchor: one.at, head: view.state.doc.lineAt(one.at).to };
      view.dispatch({ selection: range, scrollIntoView: true });
      view.focus();
    },
  };
}
