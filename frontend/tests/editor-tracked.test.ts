import { EditorView } from "@codemirror/view";
import { afterEach, describe, expect, it } from "vitest";

import { createEditor } from "@/editor/codemirror";
import { claimIn } from "@/editor/tracked";

import { SYNC } from "./corpus-data";
import { TEXT } from "./sources-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

function editor(text = TEXT) {
  const parent = document.createElement("div");
  document.body.append(parent);
  const made = createEditor(parent, text, "markdown", undefined, () => undefined);
  const view = EditorView.findFromDOM(parent.querySelector(".cm-editor") as HTMLElement)!;
  return { made, view };
}

const selected = (view: EditorView) => view.state.sliceDoc(view.state.selection.main.from, view.state.selection.main.to);

describe("a cited sentence's place in the editor", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("finds a claim's words across a line break and the citations the core took out", () => {
    const text = `Strict vocabulary\n[@${SYNC}], marked staleness \\citep[p. 2]{${SYNC}} matter.`;
    expect(claimIn(text, "Strict vocabulary, marked staleness matter.")).toEqual({ from: 0, to: text.length });
    expect(claimIn("The X. The twin keeps logs.", "The twin keeps logs.")).toEqual({ from: 7, to: 27 });
    expect(claimIn("Nothing here.", "Something else.")).toBeNull();
    expect(claimIn("Nothing here.", "--")).toBeNull();
  });

  it("marks a paragraph edited once a change touches it, and only that paragraph", () => {
    const { made, view } = editor();
    made.track([
      { id: "a", line: 3 },
      { id: "b", line: 7 },
      { id: "c", line: 99 },
    ]);
    expect(made.edited("a")).toBe(false);
    view.dispatch({ changes: { from: TEXT.indexOf("Factories"), insert: "New " } });
    expect([made.edited("a"), made.edited("b")]).toEqual([false, true]);
    expect(made.placeTracked("b").from).toBe(TEXT.indexOf("with quantum") + 4);
    expect(made.placeTracked("c").from).toBe(TEXT.length + 4);
    expect(made.placeTracked("gone")).toEqual({ from: 0, top: 0 });
    expect(made.edited("gone")).toBe(false);
    made.track([{ id: "b", line: 7 }]);
    expect(made.edited("b")).toBe(false);
  });

  it("selects the claim's sentence to retype, or its line when the words are gone", () => {
    const { made, view } = editor();
    made.track([
      { id: "f", line: 7 },
      { id: "s", line: 4 },
    ]);
    made.selectClaim("f", "Factories schedule maintenance with quantum annealers.");
    expect(selected(view)).toBe(`Factories schedule maintenance\nwith quantum annealers [@sample_dt_factory_2022].`);
    made.selectClaim("s", "Twins never sleep.");
    expect(selected(view)).toBe(`A twin keeps its state in step with the asset [@${SYNC}].`);
  });
});
