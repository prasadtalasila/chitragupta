import { StateEffect, StateField } from "@codemirror/state";
import { Decoration, EditorView } from "@codemirror/view";

// The browser stops drawing a selection once a form's text box takes the focus, so the editor marks it then.
const setHeld = StateEffect.define<boolean>();
const heldField = StateField.define<boolean>({
  create: () => false,
  update: (held, transaction) => transaction.effects.find((effect) => effect.is(setHeld))?.value ?? held,
});
const mark = Decoration.mark({ class: "cm-held" });

export const heldSelection = [
  heldField,
  EditorView.focusChangeEffect.of((_, focusing) => setHeld.of(!focusing)),
  EditorView.decorations.compute(["doc", "selection", heldField], (state) => {
    const { from, to, empty } = state.selection.main;
    return state.field(heldField) && !empty ? Decoration.set(mark.range(from, to)) : Decoration.none;
  }),
  EditorView.baseTheme({
    ".cm-held": { backgroundColor: "Highlight", color: "HighlightText" },
    // The marks move the ends of the browser's own selection, when it still draws one.
    "&:not(.cm-focused) .cm-content ::selection": { backgroundColor: "transparent" },
  }),
];
