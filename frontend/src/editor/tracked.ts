import { type EditorState, StateEffect, StateField } from "@codemirror/state";
import type { EditorView } from "@codemirror/view";

// A cited sentence's paragraph, mapped through each later change: `at` is the start of the citation's line, and
// `edited` turns true once a change touches the paragraph, until the next `track`.
interface Tracked {
  from: number;
  to: number;
  at: number;
  edited: boolean;
}

const setTracked = StateEffect.define<Map<string, Tracked>>();

export const trackedField = StateField.define<Map<string, Tracked>>({
  create: () => new Map(),
  update(tracked, transaction) {
    const set = transaction.effects.find((effect) => effect.is(setTracked));
    if (set) return set.value;
    if (!transaction.docChanged) return tracked;
    const { changes } = transaction;
    const next = new Map<string, Tracked>();
    for (const [id, one] of tracked) {
      const from = changes.mapPos(one.from, 1);
      const edited = one.edited || changes.touchesRange(one.from, one.to) !== false;
      next.set(id, { from, to: Math.max(from, changes.mapPos(one.to, -1)), at: changes.mapPos(one.at, -1), edited });
    }
    return next;
  },
});

function paragraph(state: EditorState, line: number): Tracked {
  const { doc } = state;
  const at = Math.min(Math.max(line, 1), doc.lines);
  let first = at;
  while (first > 1 && doc.line(first - 1).text.trim()) first--;
  let last = at;
  while (last < doc.lines && doc.line(last + 1).text.trim()) last++;
  return { from: doc.line(first).from, to: doc.line(last).to, at: doc.line(at).from, edited: false };
}

// A citation between two words, as Markdown or LaTeX writes it: the claim the core matched has it taken out.
const GAP = String.raw`(?:[^\p{L}\p{N}]|\[[^\]]*\]|\\[A-Za-z]+\*?(?:\[[^\]]*\])*\{[^}]*\})`;

// Where `claim`'s words run, in order, in `text`; null when they do not.
export function claimIn(text: string, claim: string): { from: number; to: number } | null {
  const words = claim.match(/[\p{L}\p{N}]+/gu);
  if (!words) return null;
  const found = new RegExp(`(?<![\\p{L}\\p{N}])${words.join(`${GAP}*`)}(?:${GAP}*?[.!?])?`, "u").exec(text);
  return found ? { from: found.index, to: found.index + found[0].length } : null;
}

export function topOf(view: EditorView, at: number): number {
  const scroller = view.scrollDOM;
  return view.lineBlockAt(at).top + view.documentTop - scroller.getBoundingClientRect().top + scroller.scrollTop;
}

export function trackedApi(view: EditorView) {
  const of = (id: string) => view.state.field(trackedField).get(id);
  return {
    track(rows: readonly { id: string; line: number }[]): void {
      view.dispatch({ effects: setTracked.of(new Map(rows.map((row) => [row.id, paragraph(view.state, row.line)]))) });
    },
    edited: (id: string) => of(id)?.edited ?? false,
    placeTracked(id: string): { from: number; top: number } {
      const at = of(id)?.at ?? 0;
      return { from: at, top: topOf(view, at) };
    },
    selectClaim(id: string, claim: string): void {
      const one = of(id)!;
      const found = claimIn(view.state.sliceDoc(one.from, one.to), claim);
      const range = found ? { anchor: one.from + found.from, head: one.from + found.to } : { anchor: one.at, head: view.state.doc.lineAt(one.at).to };
      view.dispatch({ selection: range, scrollIntoView: true });
      view.focus();
    },
  };
}
