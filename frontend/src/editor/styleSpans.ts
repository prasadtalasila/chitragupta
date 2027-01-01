import { invertedEffects } from "@codemirror/commands";
import { type ChangeDesc, StateEffect, StateField } from "@codemirror/state";
import { Decoration, EditorView } from "@codemirror/view";

import type { Level } from "./findings";

export interface Span {
  from: number;
  to: number;
  level: Level;
  // Not underlined: dismissed, or fixed and waiting for the save's style run.
  quiet: boolean;
  rule?: string;
  // A dismissed finding keeps its row, and so its span, when its rule's underlines are replaced.
  held?: boolean;
}

interface PutBack {
  id: string;
  from: number;
  to: number;
  quiet: boolean;
}

export const setSpans = StateEffect.define<Map<string, Span>>();
export const quietSpan = StateEffect.define<{ id: string; quiet: boolean }>();
// Undo's: mapping alone would leave the span of a word that was taken out empty.
const putBack = StateEffect.define<PutBack>({
  map: (one, changes) => ({ ...one, from: changes.mapPos(one.from, 1), to: changes.mapPos(one.to, -1) }),
});

function mapped(spans: Map<string, Span>, changes: ChangeDesc): Map<string, Span> {
  const next = new Map<string, Span>();
  for (const [id, span] of spans) {
    const from = changes.mapPos(span.from, 1);
    next.set(id, { ...span, from, to: Math.max(from, changes.mapPos(span.to, -1)) });
  }
  return next;
}

// Every style finding's span, mapped through each later change, so a card and its underline follow the words. A fix
// from before the last style run can be undone after it: its id is gone.
export const spansField = StateField.define<Map<string, Span>>({
  create: () => new Map(),
  update(spans, transaction) {
    let next = transaction.docChanged ? mapped(spans, transaction.changes) : spans;
    for (const effect of transaction.effects) {
      if (effect.is(setSpans)) next = effect.value;
      const span = (effect.is(quietSpan) || effect.is(putBack)) && next.get(effect.value.id);
      if (span) next = new Map(next).set(effect.value.id, { ...span, ...effect.value });
    }
    return next;
  },
  provide: (field) =>
    EditorView.decorations.from(field, (spans) =>
      Decoration.set(
        [...spans.values()].filter((span) => !span.quiet && span.to > span.from).map((span) => Decoration.mark({ class: `cm-style-${span.level}` }).range(span.from, span.to)),
        true,
      ),
    ),
});

// An undone fix underlines its words again. A dismissal changes no text, and is no step of Undo.
export const quietHistory = invertedEffects.of((transaction) =>
  transaction.docChanged
    ? transaction.effects.flatMap((effect) => {
        if (effect.is(putBack)) return [quietSpan.of({ id: effect.value.id, quiet: true })];
        const span = effect.is(quietSpan) && transaction.startState.field(spansField).get(effect.value.id);
        return span ? [putBack.of({ id: effect.value.id, from: span.from, to: span.to, quiet: span.quiet })] : [];
      })
    : [],
);
