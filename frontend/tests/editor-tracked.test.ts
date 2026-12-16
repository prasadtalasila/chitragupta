import { EditorView } from "@codemirror/view";
import { afterEach, describe, expect, it } from "vitest";

import { createEditor } from "@/editor/codemirror";
import { claimsIn } from "@/editor/tracked";

import { FACTORY, SYNC } from "./corpus-data";
import { TEXT } from "./sources-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

const FACTORIES = "Factories schedule maintenance with quantum annealers.";
const STEP = "A twin keeps its state in step with the asset.";

function editor(text = TEXT) {
  const parent = document.createElement("div");
  document.body.append(parent);
  const made = createEditor(parent, text, "markdown", undefined, () => undefined);
  const view = EditorView.findFromDOM(parent.querySelector(".cm-editor") as HTMLElement)!;
  return { made, view };
}

const selected = (view: EditorView) => view.state.sliceDoc(view.state.selection.main.from, view.state.selection.main.to);
const rows = () => [
  { id: "s", line: 4, claim: STEP },
  { id: "f", line: 7, claim: FACTORIES },
];

describe("a cited sentence's place in the editor", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("finds a claim's words across a line break and the citations the core took out, to its punctuation", () => {
    const text = `Strict vocabulary\n[@${SYNC}], marked staleness \\citep[p. 2]{${SYNC}} matter.`;
    expect(claimsIn(text, "Strict vocabulary, marked staleness matter.")).toEqual([{ from: 0, to: text.length }]);
    expect(claimsIn("The X. The twin keeps logs.", "The twin keeps logs.")).toEqual([{ from: 7, to: 27 }]);
    expect(claimsIn("Nothing here.", "Something else.")).toEqual([]);
    expect(claimsIn("Nothing here.", "--")).toEqual([]);
  });

  it("never matches a claim inside a longer sentence", () => {
    expect(claimsIn("Twins drift slowly.", "Twins drift.")).toEqual([]);
    expect(claimsIn("Twins drifting.", "Twins drift")).toEqual([]);
    expect(claimsIn("Twins drift, then stop.", "Twins drift")).toEqual([{ from: 0, to: 11 }]);
  });

  it("fails fast on many bracketed groups that lead nowhere", () => {
    const started = performance.now();
    expect(claimsIn(`Twins ${"[ ] ".repeat(28)}drift slowly`, "Twins drift.")).toEqual([]);
    expect(performance.now() - started).toBeLessThan(200);
  });

  it("marks a paragraph edited once a change touches it, and only that paragraph", () => {
    const { made, view } = editor();
    made.track([...rows(), { id: "c", line: 99, claim: "Gone." }]);
    expect([made.unsaved("s"), made.unsaved("f"), made.unsaved("c")]).toEqual([false, false, true]);
    view.dispatch({ changes: { from: TEXT.indexOf("Factories"), insert: "New " } });
    expect([made.unsaved("s"), made.unsaved("f")]).toEqual([false, true]);
    expect(made.placeTracked("f").from).toBe(TEXT.indexOf("with quantum") + 4);
    expect(made.placeTracked("gone")).toEqual({ from: 0, top: 0 });
    expect([made.unsaved("gone"), made.saved("gone")]).toEqual([false, false]);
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
    expect(made.placeTracked("f").from).toBe(TEXT.indexOf("with quantum") + 21);
  });

  it("turns an unsaved edit into a saved one at a save, until the cards are read against the saved text", () => {
    const { made, view } = editor();
    made.track(rows());
    view.dispatch({ changes: { from: TEXT.indexOf("schedule"), insert: "often " } });
    made.markBase(false);
    expect([made.unsaved("f"), made.saved("f")]).toEqual([false, true]);
    made.track([{ id: "f", line: 7, claim: "Factories often schedule maintenance with quantum annealers." }]);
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

  it("selects the claim's sentence to retype, the occurrence on its own line, or its line when the words are gone", () => {
    const twice = `Twins drift [@${SYNC}].\nTwins drift [@${FACTORY}].\n`;
    const { made, view } = editor(twice);
    made.track([
      { id: "a", line: 1, claim: "Twins drift." },
      { id: "b", line: 2, claim: "Twins drift." },
    ]);
    made.selectClaim("b", "Twins drift.");
    expect(view.state.selection.main.from).toBe(twice.indexOf("\n") + 1);
    made.selectClaim("a", "Twins never sleep.");
    expect(selected(view)).toBe(`Twins drift [@${SYNC}].`);
    const other = editor();
    other.made.track(rows());
    other.made.selectClaim("f", FACTORIES);
    expect(selected(other.view)).toBe(`Factories schedule maintenance\nwith quantum annealers [@${FACTORY}].`);
  });
});
