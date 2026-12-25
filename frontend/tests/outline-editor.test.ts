import { foldedRanges } from "@codemirror/language";
import { EditorView, runScopeHandlers } from "@codemirror/view";
import { afterEach, describe, expect, it } from "vitest";

import { createEditor, type Editor } from "@/editor/codemirror";

import { INTEROP, OVERVIEW } from "./corpus-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

const TEXT = ["## 1. First", "queries:", "- a query", "", "picks:", `- \`${OVERVIEW}\`, p. 1: One.`, `- \`${INTEROP}\`, p. ?: Two.`, "", "## 2. Second", "brief: two"].join("\n");

let editor: Editor;

function open(text = TEXT, outline = true): EditorView {
  const parent = document.body.appendChild(document.createElement("div"));
  editor = createEditor(parent, text, "markdown", undefined, () => undefined, undefined, undefined, outline);
  return EditorView.findFromDOM(parent.querySelector(".cm-editor") as HTMLElement)!;
}

function folded(view: EditorView): number[][] {
  const found: number[][] = [];
  foldedRanges(view.state).between(0, view.state.doc.length, (from, to) => void found.push([view.state.doc.lineAt(from).number, view.state.doc.lineAt(to).number]));
  return found;
}

function pill(): HTMLElement {
  return document.querySelector<HTMLElement>(".cm-picks-count")!;
}

function press(view: EditorView, line: number, key: "{" | "}"): void {
  view.dispatch({ selection: { anchor: view.state.doc.line(line).from } });
  runScopeHandlers(view, new KeyboardEvent("keydown", { key, keyCode: key === "{" ? 219 : 221, ctrlKey: true, shiftKey: true }), "editor");
}

afterEach(() => {
  editor.destroy();
  document.body.innerHTML = "";
});

describe("an outline in Edit", () => {
  it("opens with its picks folded behind their count, which shows and hides them, and changes no text", () => {
    const view = open();
    expect(folded(view)).toEqual([[5, 7]]);
    expect(pill().textContent).toBe("2 picks");
    expect(document.querySelector(".cm-foldPlaceholder")).toBeNull();
    pill().dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true }));
    expect(folded(view)).toEqual([]);
    expect(document.querySelector(".cm-content")!.textContent).toContain("One.");
    pill().dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true }));
    expect(folded(view)).toEqual([[5, 7]]);
    expect(editor.text()).toBe(TEXT);
  });

  it("folds a section and a queries list from the keyboard, behind a mark that unfolds them", () => {
    const view = open();
    press(view, 2, "{");
    expect(folded(view)).toEqual([[2, 3], [5, 7]]);
    press(view, 2, "}");
    expect(folded(view)).toEqual([[5, 7]]);
    press(view, 1, "{");
    expect(folded(view)).toContainEqual([1, 7]);
    document.querySelector<HTMLElement>(".cm-foldPlaceholder")!.click();
    expect(folded(view)).toEqual([[5, 7]]);
  });

  it("labels each pick the ledger does not hold, once the ledger is read", () => {
    const view = open();
    editor.goto(7);
    expect(folded(view)).toEqual([]);
    editor.ledger(null);
    expect(document.querySelector(".cm-not-in-ledger")).toBeNull();
    editor.ledger(new Set([OVERVIEW]));
    expect(pill().textContent).toBe("2 picks · 1 not parsed in your corpus");
    const labels = [...document.querySelectorAll(".cm-not-in-ledger")];
    expect(labels).toHaveLength(1);
    expect(labels[0]!.closest(".cm-line")!.textContent).toBe(`- \`${INTEROP}\`Not a parsed paper in your corpus, p. ?: Two.`);
    expect(editor.text()).toBe(TEXT);
    view.dispatch({ changes: { from: view.state.doc.length, insert: "x" } });
    expect(document.querySelectorAll(".cm-not-in-ledger")).toHaveLength(1);
  });

  it("counts a pick typed in, and folds the picks again when the text is replaced", () => {
    const view = open();
    editor.goto(6);
    view.dispatch({ changes: { from: view.state.doc.line(7).to, insert: `\n- \`${OVERVIEW}\`, p. 3: Three.` } });
    expect(pill().textContent).toBe("3 picks");
    editor.replace(TEXT);
    expect(folded(view)).toEqual([[5, 7]]);
  });

  it("folds nothing in another file", () => {
    const view = open(TEXT, false);
    editor.ledger(new Set());
    expect(folded(view)).toEqual([]);
    expect(pill()).toBeNull();
    expect(document.querySelector(".cm-foldGutter")).toBeNull();
  });
});
