import { EditorView } from "@codemirror/view";
import { afterEach, describe, expect, it } from "vitest";

import { createEditor } from "@/editor/codemirror";

import { FACTORY, INTEROP, SYNC } from "./corpus-data";
import { spanOf, TEXT } from "./sources-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

const FACTORIES = `Factories schedule maintenance\nwith quantum annealers [@${FACTORY}].`;
const STEP = `A twin keeps its state in step with the asset [@${SYNC}].`;
const SHIFTS = `Lines run three shifts [@${INTEROP}].`;

function editor(text = TEXT) {
  const parent = document.createElement("div");
  document.body.append(parent);
  const made = createEditor(parent, text, "markdown", undefined, () => undefined);
  const view = EditorView.findFromDOM(parent.querySelector(".cm-editor") as HTMLElement)!;
  return { made, view };
}

const selected = (view: EditorView) => view.state.sliceDoc(view.state.selection.main.from, view.state.selection.main.to);
const rows = () => [
  { id: "s", line: 4, span: spanOf(STEP) },
  { id: "f", line: 7, span: spanOf(FACTORIES) },
  { id: "i", line: 7, span: spanOf(SHIFTS) },
];

describe("a cited sentence's place in the editor, from the span the core sent", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("marks a sentence edited once a change touches it, and not its neighbour on the same line", () => {
    const { made, view } = editor();
    made.track(rows());
    expect([made.unsaved("s"), made.unsaved("f"), made.unsaved("i")]).toEqual([false, false, false]);
    view.dispatch({ changes: { from: TEXT.indexOf("schedule"), insert: "often " } });
    expect([made.unsaved("s"), made.unsaved("f"), made.unsaved("i")]).toEqual([false, true, false]);
    expect(made.placeTracked("i").from).toBe(TEXT.indexOf("with quantum") + 6);
    expect(made.placeTracked("gone")).toEqual({ from: 0, top: 0 });
    expect([made.unsaved("gone"), made.saved("gone")]).toEqual([false, false]);
  });

  it("dashes a card the core sent no span for", () => {
    const { made } = editor();
    made.track([{ id: "e", line: 4, span: null }]);
    expect(made.unsaved("e")).toBe(true);
    expect(made.placeTracked("e").from).toBe(TEXT.indexOf("A twin"));
  });

  it("keeps an unsaved edit edited however often the cards are read again", () => {
    const { made, view } = editor();
    made.track(rows());
    view.dispatch({ changes: { from: TEXT.indexOf("schedule"), insert: "often " } });
    made.track(rows());
    expect([made.unsaved("s"), made.unsaved("f")]).toEqual([false, true]);
  });

  it("places cards by the lines on disk when unsaved lines sit above them", () => {
    const { made, view } = editor();
    view.dispatch({ changes: { from: 0, insert: "Intro.\n\nMore intro.\n\n" } });
    made.track(rows());
    expect([made.unsaved("s"), made.unsaved("f")]).toEqual([false, false]);
    made.selectClaim("f");
    expect(selected(view)).toBe(FACTORIES);
  });

  it("turns an unsaved edit into a saved one at a save, until the cards are read against the saved text", () => {
    const { made, view } = editor();
    made.track(rows());
    view.dispatch({ changes: { from: TEXT.indexOf("schedule"), insert: "often " } });
    made.markBase(false);
    expect([made.unsaved("f"), made.saved("f")]).toEqual([false, true]);
    made.track([{ id: "f", line: 7, span: spanOf(FACTORIES.replace("schedule", "often schedule"), view.state.doc.toString()) }]);
    expect([made.unsaved("f"), made.saved("f")]).toEqual([false, false]);
  });

  it("marks every card edited in a buffer kept from before, until it is saved", () => {
    const { made } = editor();
    made.markBase(true);
    made.track(rows());
    expect([made.unsaved("s"), made.unsaved("f")]).toEqual([true, true]);
    made.markBase(false);
    made.track(rows());
    expect([made.unsaved("s"), made.unsaved("f")]).toEqual([false, false]);
  });

  it("selects the sentence the core named, counting columns in characters past an emoji", () => {
    const text = `😀 Twins drift [@${SYNC}]. Twins drift [@${FACTORY}].\n`;
    const { made, view } = editor(text);
    made.track([{ id: "b", line: 1, span: { from_line: 1, from_col: 19 + SYNC.length, to_line: 1, to_col: 35 + SYNC.length + FACTORY.length } }]);
    made.selectClaim("b");
    expect(selected(view)).toBe(`Twins drift [@${FACTORY}].`);
  });

  it("holds a span past the end of the text at its end", () => {
    const { made, view } = editor("One line.");
    made.track([{ id: "x", line: 9, span: { from_line: 9, from_col: 4, to_line: 12, to_col: 99 } }]);
    made.selectClaim("x");
    expect(view.state.selection.main.from).toBe(9);
  });

  it("tracks 500 cards in well under a frame's worth of time", () => {
    const lines = Array.from({ length: 500 }, (_, index) => `Sentence ${index} cites a paper [@${SYNC}].`);
    const { made } = editor(lines.join("\n\n"));
    const many = lines.map((line, index) => ({ id: `c${index}`, line: index * 2 + 1, span: { from_line: index * 2 + 1, from_col: 0, to_line: index * 2 + 1, to_col: line.length } }));
    const started = performance.now();
    made.track(many);
    expect(performance.now() - started).toBeLessThan(50);
    expect(made.unsaved("c499")).toBe(false);
  });
});
