import { StateEffect, StateField } from "@codemirror/state";
import { EditorView, layer, RectangleMarker } from "@codemirror/view";

// The browser stops drawing a selection once a form's text box takes the focus, so the editor draws it then: behind
// the text, since marks in it would move the ends of the browser's own selection.
const setHeld = StateEffect.define<boolean>();
const heldField = StateField.define<boolean>({
  create: () => false,
  update: (held, transaction) => transaction.effects.find((effect) => effect.is(setHeld))?.value ?? held,
});

export const heldSelection = [
  heldField,
  EditorView.focusChangeEffect.of((_, focusing) => setHeld.of(!focusing)),
  layer({
    above: false,
    class: "cm-held-layer",
    update: (update) => update.transactions.length > 0,
    markers(view) {
      const { main } = view.state.selection;
      return view.state.field(heldField) && !main.empty ? RectangleMarker.forRange(view, "cm-held", main) : [];
    },
  }),
  EditorView.baseTheme({
    ".cm-held": { backgroundColor: "color-mix(in srgb, Highlight 40%, transparent)" },
    // Forced colours take every background away.
    "@media (forced-colors: active)": { ".cm-held": { forcedColorAdjust: "none", backgroundColor: "transparent", outline: "2px solid Highlight" } },
  }),
];
