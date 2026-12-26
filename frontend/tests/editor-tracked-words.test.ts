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

const rows = () => [
  { id: "s", line: 4, span: spanOf(STEP) },
  { id: "f", line: 7, span: spanOf(FACTORIES) },
  { id: "i", line: 7, span: spanOf(SHIFTS) },
];

describe("a tracked sentence's words, compared with the file's", () => {
  afterEach(() => {
    document.body.innerHTML = "";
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

  it("has its words and its place again once a deletion wider than it is undone, and after a redo and an undo", () => {
    const { made, view } = editor();
    const from = TEXT.indexOf(STEP);
    const cuts = [
      { from: from - 1, to: from + STEP.length + 1 },
      { from: from - 1, to: from + 10 },
      { from: from + 10, to: from + STEP.length + 1 },
      { from: 0, to: TEXT.length },
    ];
    for (const cut of cuts) {
      made.track("Sources", rows());
      view.dispatch({ changes: cut });
      expect(made.unsaved("Sources", "s")).toBe(true);
      undo(view);
      redo(view);
      expect(made.unsaved("Sources", "s")).toBe(true);
      undo(view);
      expect([made.unsaved("Sources", "s"), made.unsaved("Sources", "f")]).toEqual([false, false]);
      expect(made.reads("Sources", "s", STEP)).toBe(true);
    }
  });

  it("stays edited when its words were cut and put back by hand, since its place is lost", () => {
    const { made, view } = editor();
    made.track("Sources", rows());
    const from = TEXT.indexOf(STEP);
    view.dispatch({ changes: { from, to: from + STEP.length } });
    view.dispatch({ changes: { from, insert: STEP } });
    expect(made.unsaved("Sources", "s")).toBe(true);
  });

  it("tells the edited sentence from the others in a new editor that is given the old one's base", () => {
    const first = editor();
    first.view.dispatch({ changes: { from: TEXT.indexOf("schedule"), insert: "often " } });
    first.view.dispatch({ changes: { from: 0, insert: "Above.\n\n" } });
    const again = editor(first.made.text());
    again.made.markBase(first.made.base()!);
    again.made.track("Sources", rows());
    expect([again.made.unsaved("Sources", "s"), again.made.unsaved("Sources", "f")]).toEqual([false, true]);
    expect(again.made.reads("Sources", "s", STEP)).toBe(true);
    again.made.markBase(true);
    expect(again.made.base()).toBeNull();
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
