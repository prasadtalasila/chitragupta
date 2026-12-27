import { undo } from "@codemirror/commands";
import { EditorView } from "@codemirror/view";
import { afterEach, describe, expect, it } from "vitest";

import { createEditor } from "@/editor/codemirror";

import { SYNC } from "./corpus-data";
import { spanOf } from "./sources-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

const rows = (...lines: string[]) => lines.join("\n");
const words = (text: string) => text.split(/\s+/);

const TWO = `A twin keeps its state in step [@${SYNC}].`;
const NEXT = "Factories schedule their maintenance with annealers that run every night.";
const NEXT_WRAPPED = NEXT.replace("their ", "their\n");
const DRAFT = rows("Digital twins mirror a physical asset and all of its parts.", TWO, NEXT_WRAPPED, "The end.");
const LONG = `A twin keeps its state in step with the asset it mirrors, within a second [@${SYNC}].`;

function editor(text = DRAFT) {
  const parent = document.createElement("div");
  document.body.append(parent);
  const made = createEditor(parent, text, "markdown", undefined, () => undefined);
  const view = EditorView.findFromDOM(parent.querySelector(".cm-editor") as HTMLElement)!;
  made.track("Feedback", [{ id: "p", line: 2, span: spanOf(TWO, text) }]);
  return { made, view };
}

describe("the sentences tracked in a paragraph that is wrapped again", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  const others = () => [
    { id: "before", line: 1, span: spanOf(DRAFT.split("\n")[0]!, DRAFT) },
    { id: "next", line: 3, span: spanOf(NEXT_WRAPPED, DRAFT) },
  ];

  it("keep their words, and are not edited", () => {
    const { made } = editor();
    made.track("Sources", others());
    expect(made.replaceClaim("Feedback", "p", TWO, LONG)).toBe(true);
    expect(made.text().split("\n").every((line) => line.length <= DRAFT.split("\n")[0]!.length)).toBe(true);
    const next = made.claim("Sources", "next")!;
    expect(next).not.toBe(NEXT_WRAPPED);
    expect(next).toContain("\n");
    expect(words(next)).toEqual(words(NEXT));
    expect(made.reads("Sources", "next", NEXT)).toBe(true);
    expect(["before", "next"].map((id) => made.unsaved("Sources", id))).toEqual([false, false]);
    made.track("Sources", others());
    expect(["before", "next"].map((id) => made.unsaved("Sources", id))).toEqual([false, false]);
    expect(made.replaceClaim("Sources", "next", NEXT_WRAPPED, "It ends.")).toBe(true);
  });

  it("hold the suggestion as it was put in, and one Undo takes it all back", () => {
    const { made, view } = editor();
    made.replaceClaim("Feedback", "p", TWO, LONG);
    expect(made.claim("Feedback", "p")).toContain("\n");
    expect(words(made.claim("Feedback", "p")!)).toEqual(words(LONG));
    expect([made.reads("Feedback", "p", LONG), made.unsaved("Feedback", "p")]).toEqual([true, true]);
    undo(view);
    expect(made.text()).toBe(DRAFT);
    expect(made.claim("Feedback", "p")).toBe(TWO);
  });

  it("hold the suggestion alone when a break goes before it", () => {
    const text = rows("- aaaa bbbb x.", "  cc");
    const { made } = editor(rows("Intro.", text));
    made.track("Feedback", [{ id: "p", line: 2, span: { from_line: 2, from_col: 12, to_line: 2, to_col: 14 } }]);
    made.replaceClaim("Feedback", "p", "x.", "dddddd e.");
    expect(made.text()).toBe(rows("Intro.", "- aaaa bbbb", "  dddddd e. cc"));
    expect(made.claim("Feedback", "p")).toBe("dddddd e.");
  });

  const quoted = (text: string) => text.split("\n").map((line) => `> ${line}`).join("\n");
  const spanIn = (sentence: string, text: string) => [{ id: "s", line: spanOf(sentence, text).from_line, span: spanOf(sentence, text) }];
  const changed = (text: string, sentence: string, change: (view: EditorView, at: number) => void) => {
    const { made, view } = editor(text);
    made.track("Sources", spanIn(sentence, text));
    change(view, text.indexOf(sentence) + sentence.indexOf(" "));
    const now = made.text();
    const seen = { unsaved: made.unsaved("Sources", "s"), reads: made.reads("Sources", "s", sentence) };
    made.track("Sources", spanIn(sentence, text));
    const again = made.unsaved("Sources", "s");
    const replaced = made.replaceClaim("Sources", "s", sentence, "It ends.");
    if (!replaced) expect(made.text()).toBe(now);
    return { ...seen, again, replaced };
  };
  const EDITED = { unsaved: true, reads: false, again: true, replaced: false };
  const SAME = { unsaved: false, reads: true, again: false, replaced: true };
  const swap = (insert: string) => (view: EditorView, at: number) => view.dispatch({ changes: { from: at, to: at + 1, insert } });
  const type = (keys: string) => (view: EditorView, at: number) => {
    for (const [index, key] of [...keys].entries()) view.dispatch({ changes: { from: at + index, insert: key }, userEvent: "input.type" });
  };

  it.each([
    ["a paragraph break typed in it", type("\n\n"), DRAFT, TWO],
    ["a paragraph break put for a space", swap("\n\n"), DRAFT, TWO],
    ["a quote mark typed in it", type("\n>"), DRAFT, TWO],
    ["a quote mark put for a space", swap("\n> "), DRAFT, TWO],
    ["a deeper quote mark in a quote", swap("\n> > "), quoted(DRAFT), TWO],
    ["a line without its quote's mark", swap("\n"), quoted(DRAFT), TWO],
    ["a paragraph break in a quote", swap("\n>\n> "), quoted(DRAFT), TWO],
  ])("are edited by %s", (_, change, text, sentence) => {
    expect(changed(text, sentence, change)).toEqual(EDITED);
  });

  it("are edited when a line break for one of two spaces parts a paragraph", () => {
    expect(changed(rows("Intro.", "Twins \ndrift."), "Twins \ndrift.", swap("\n"))).toEqual(EDITED);
  });

  it.each([
    ["in a paragraph", swap("\n"), DRAFT],
    ["in a quote", swap("\n> "), quoted(DRAFT)],
    ["in a quote in a quote", swap("\n> > "), quoted(quoted(DRAFT))],
  ])("are the same words when only wrapped otherwise %s", (_, change, text) => {
    expect(changed(text, TWO, change)).toEqual(SAME);
  });

  it("keep their words in a quote that is wrapped again", () => {
    const text = quoted(DRAFT);
    const { made } = editor(text);
    made.track("Feedback", spanIn(TWO, text));
    made.track("Sources", spanIn(DRAFT.split("\n")[0]!, text));
    expect(made.replaceClaim("Feedback", "s", TWO, LONG)).toBe(true);
    expect(made.claim("Feedback", "s")).toContain("\n> ");
    expect([made.reads("Feedback", "s", LONG), made.unsaved("Sources", "s")]).toEqual([true, false]);
  });
});
