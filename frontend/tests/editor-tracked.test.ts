import { redo, undo } from "@codemirror/commands";
import { Transaction } from "@codemirror/state";
import { EditorView } from "@codemirror/view";
import { afterEach, describe, expect, it } from "vitest";

import { createEditor } from "@/editor/codemirror";
import type { StyleFinding } from "@/editor/findings";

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
    made.track("Sources", rows());
    expect([made.unsaved("Sources", "s"), made.unsaved("Sources", "f"), made.unsaved("Sources", "i")]).toEqual([false, false, false]);
    view.dispatch({ changes: { from: TEXT.indexOf("schedule"), insert: "often " } });
    expect([made.unsaved("Sources", "s"), made.unsaved("Sources", "f"), made.unsaved("Sources", "i")]).toEqual([false, true, false]);
    expect(made.placeTracked("Sources", "i").from).toBe(TEXT.indexOf("with quantum") + 6);
    expect(made.placeTracked("Sources", "gone")).toEqual({ from: 0, top: 0 });
    expect([made.unsaved("Sources", "gone"), made.saved("Sources", "gone"), made.claim("Sources", "gone")]).toEqual([false, false, null]);
  });

  it("dashes a card the core sent no span for", () => {
    const { made } = editor();
    made.track("Sources", [{ id: "e", line: 4, span: null }]);
    expect(made.unsaved("Sources", "e")).toBe(true);
    expect(made.placeTracked("Sources", "e").from).toBe(TEXT.indexOf("A twin"));
  });

  it("keeps an unsaved edit edited however often the cards are read again", () => {
    const { made, view } = editor();
    made.track("Sources", rows());
    view.dispatch({ changes: { from: TEXT.indexOf("schedule"), insert: "often " } });
    made.track("Sources", rows());
    expect([made.unsaved("Sources", "s"), made.unsaved("Sources", "f")]).toEqual([false, true]);
  });

  it("places cards by the lines on disk when unsaved lines sit above them", () => {
    const { made, view } = editor();
    view.dispatch({ changes: { from: 0, insert: "Intro.\n\nMore intro.\n\n" } });
    made.track("Sources", rows());
    expect([made.unsaved("Sources", "s"), made.unsaved("Sources", "f")]).toEqual([false, false]);
    made.selectClaim("Sources", "f");
    expect(selected(view)).toBe(FACTORIES);
  });

  it("turns an unsaved edit into a saved one at a save, until the cards are read against the saved text", () => {
    const { made, view } = editor();
    made.track("Sources", rows());
    view.dispatch({ changes: { from: TEXT.indexOf("schedule"), insert: "often " } });
    made.markBase(false);
    expect([made.unsaved("Sources", "f"), made.saved("Sources", "f")]).toEqual([false, true]);
    made.track("Sources", [{ id: "f", line: 7, span: spanOf(FACTORIES.replace("schedule", "often schedule"), view.state.doc.toString()) }]);
    expect([made.unsaved("Sources", "f"), made.saved("Sources", "f")]).toEqual([false, false]);
  });

  it("marks every card edited in a buffer kept from before, until it is saved", () => {
    const { made } = editor();
    made.markBase(true);
    made.track("Sources", rows());
    expect([made.unsaved("Sources", "s"), made.unsaved("Sources", "f")]).toEqual([true, true]);
    made.markBase(false);
    made.track("Sources", rows());
    expect([made.unsaved("Sources", "s"), made.unsaved("Sources", "f")]).toEqual([false, false]);
  });

  it("selects the sentence the core named, counting columns in characters past an emoji", () => {
    const text = `😀 Twins drift [@${SYNC}]. Twins drift [@${FACTORY}].\n`;
    const { made, view } = editor(text);
    made.track("Sources", [{ id: "b", line: 1, span: { from_line: 1, from_col: 19 + SYNC.length, to_line: 1, to_col: 35 + SYNC.length + FACTORY.length } }]);
    made.selectClaim("Sources", "b");
    expect(selected(view)).toBe(`Twins drift [@${FACTORY}].`);
  });

  it("holds a span past the end of the text at its end", () => {
    const { made, view } = editor("One line.");
    made.track("Sources", [{ id: "x", line: 9, span: { from_line: 9, from_col: 4, to_line: 12, to_col: 99 } }]);
    made.selectClaim("Sources", "x");
    expect(view.state.selection.main.from).toBe(9);
  });

  it("tracks 500 cards in well under a frame's worth of time", () => {
    const lines = Array.from({ length: 500 }, (_, index) => `Sentence ${index} cites a paper [@${SYNC}].`);
    const { made } = editor(lines.join("\n\n"));
    const many = lines.map((line, index) => ({ id: `c${index}`, line: index * 2 + 1, span: { from_line: index * 2 + 1, from_col: 0, to_line: index * 2 + 1, to_col: line.length } }));
    const started = performance.now();
    made.track("Sources", many);
    expect(performance.now() - started).toBeLessThan(50);
    expect(made.unsaved("Sources", "c499")).toBe(false);
  });

  it("replaces a passage's own words and nothing else, whatever stands before it on the line", () => {
    const text = ["Intro.", "\u{1f600} é twins mirror", "a physical asset, always."].join("\n");
    const match = "twins mirror\na physical asset";
    const { made, view } = editor(text);
    made.track("Verbatim", [{ id: "p", line: 2, span: { from_line: 2, from_col: 4, to_line: 3, to_col: 16 } }]);
    expect(made.replaceClaim("Verbatim", "p", match, `"${match}"`)).toBe(true);
    expect(made.text()).toBe(text.replace(match, `"${match}"`));
    expect(made.unsaved("Verbatim", "p")).toBe(true);
    made.selectClaim("Verbatim", "p");
    expect(selected(view)).toBe(`"${match}"`);
  });

  it("changes nothing once the passage reads otherwise, or is no longer tracked", () => {
    const { made, view } = editor();
    made.track("Verbatim", [{ id: "p", line: 4, span: spanOf(STEP) }]);
    expect(made.replaceClaim("Verbatim", "gone", STEP, "x")).toBe(false);
    view.dispatch({ changes: { from: TEXT.indexOf("keeps"), insert: "always " } });
    const now = made.text();
    expect(made.replaceClaim("Verbatim", "p", STEP, `"${STEP}"`)).toBe(false);
    expect(made.text()).toBe(now);
  });

  it("selects nothing, and says so, for a passage it no longer tracks", () => {
    const { made, view } = editor();
    made.track("Verbatim", [{ id: "p", line: 4, span: spanOf(STEP) }]);
    expect(made.selectClaim("Verbatim", "p")).toBe(true);
    view.dispatch({ selection: { anchor: 0 } });
    made.track("Verbatim", []);
    expect(made.selectClaim("Verbatim", "p")).toBe(false);
    expect(view.state.selection.main.empty).toBe(true);
  });

  it("follows a replaced passage through Undo and Redo, past a change that is not in the history", () => {
    const { made, view } = editor();
    made.track("Feedback", [{ id: "p", line: 4, span: spanOf(STEP) }]);
    made.replaceClaim("Feedback", "p", STEP, "A shorter one.");
    expect(made.reads("Feedback", "p", "A shorter one.")).toBe(true);
    view.dispatch({ changes: { from: 0, insert: "New. " }, annotations: Transaction.addToHistory.of(false) });
    undo(view);
    expect(made.reads("Feedback", "p", STEP)).toBe(true);
    redo(view);
    expect(made.reads("Feedback", "p", "A shorter one.")).toBe(true);
    made.track("Feedback", []);
    undo(view);
    expect(made.reads("Feedback", "p", STEP)).toBe(false);
  });

  it("is unedited again once its edit is undone or typed back, and edited by an Undo past a save", () => {
    const { made, view } = editor();
    made.track("Sources", rows());
    const at = TEXT.indexOf("schedule");
    view.dispatch({ changes: { from: at, insert: "often " } });
    expect(made.unsaved("Sources", "f")).toBe(true);
    undo(view);
    expect(made.unsaved("Sources", "f")).toBe(false);
    view.dispatch({ changes: { from: at, insert: "often " } });
    view.dispatch({ changes: { from: at, to: at + 6 } });
    expect(made.unsaved("Sources", "f")).toBe(false);
    view.dispatch({ changes: { from: at, insert: "often " } });
    made.markBase(false);
    undo(view);
    expect([made.unsaved("Sources", "f"), made.saved("Sources", "f")]).toEqual([true, true]);
  });

  it("is not edited by lines put before it", () => {
    const { made, view } = editor();
    made.track("Sources", rows());
    view.dispatch({ changes: { from: TEXT.indexOf(STEP), insert: "\n\n" } });
    expect(made.unsaved("Sources", "s")).toBe(false);
  });

  it("tells the sentence edited and undone from the one edited after it", () => {
    const { made, view } = editor();
    made.track("Sources", rows());
    view.dispatch({ changes: { from: TEXT.indexOf("keeps"), insert: "always " } });
    undo(view);
    view.dispatch({ changes: { from: TEXT.indexOf("schedule"), insert: "often " } });
    expect([made.unsaved("Sources", "s"), made.unsaved("Sources", "f")]).toEqual([false, true]);
  });

  it("is edited by words added just after it, and when it is replaced or deleted whole", () => {
    for (const insert of [`${STEP} It lags.`, "Another.", ""]) {
      const { made, view } = editor();
      made.track("Sources", rows());
      const from = TEXT.indexOf(STEP);
      if (insert.startsWith(STEP)) view.dispatch({ changes: { from: from + STEP.length, insert: " It lags." } });
      else view.dispatch({ changes: { from, to: from + STEP.length, insert } });
      expect(made.unsaved("Sources", "s")).toBe(true);
      undo(view);
      expect(made.unsaved("Sources", "s")).toBe(false);
    }
  });

  it("knows whether a replacement is in the text, through Undo, Redo, an edit by hand and a new reading", () => {
    const { made, view } = editor();
    const row = { id: "p", line: 4, span: spanOf(STEP) };
    made.track("Feedback", [row]);
    const seen = [made.holds("Feedback", "p")];
    made.replaceClaim("Feedback", "p", STEP, "A shorter one.");
    seen.push(made.holds("Feedback", "p"));
    undo(view);
    seen.push(made.holds("Feedback", "p"));
    redo(view);
    seen.push(made.holds("Feedback", "p"));
    view.dispatch({ changes: { from: made.text().indexOf("shorter"), insert: "much " } });
    seen.push(made.holds("Feedback", "p"));
    made.track("Feedback", [{ ...row, taken: true }]);
    seen.push(made.holds("Feedback", "p"));
    expect(seen).toEqual([false, true, false, true, true, true]);
    expect(made.holds("Feedback", "gone")).toBeNull();
  });

  it("survives the Undo of a fix from before the last style run", () => {
    const { made, view } = editor();
    const from = TEXT.indexOf("schedule");
    const found = { id: "x", from, to: from + 8, line: 7, level: "warning" } as unknown as StyleFinding;
    made.mark([found]);
    made.applyFix("x", "schedule", { label: "Delete", text: "", lead: "", trail: "", replacement: "" });
    made.mark([]);
    undo(view);
    expect(made.text()).toBe(TEXT);
    expect(document.querySelector(".cm-style-warning")).toBeNull();
  });

  it("underlines an undone fix's words where they are, past a change that is not in the history", () => {
    const { made, view } = editor();
    const from = TEXT.indexOf("schedule");
    made.mark([{ id: "x", from, to: from + 8, line: 7, level: "warning" } as unknown as StyleFinding]);
    made.applyFix("x", "schedule", { label: "Delete", text: "", lead: "", trail: "", replacement: "" });
    view.dispatch({ changes: { from: 0, insert: "New. " }, annotations: Transaction.addToHistory.of(false) });
    undo(view);
    expect(document.querySelector(".cm-style-warning")!.textContent).toBe("schedule");
  });
});
