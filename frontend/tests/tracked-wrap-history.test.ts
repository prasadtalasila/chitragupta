import { isolateHistory, redo, undo, undoDepth } from "@codemirror/commands";
import { EditorView } from "@codemirror/view";
import { afterEach, describe, expect, it } from "vitest";

import { createEditor, type Editor } from "@/editor/codemirror";

import { SYNC } from "./corpus-data";
import { spanOf } from "./sources-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

const BEFORE = "Digital twins mirror a physical asset and all of its parts.";
const OWN = `A twin keeps its state in step [@${SYNC}].`;
const NEXT = ["Factories schedule their", "maintenance with annealers that run every night."];
const LONG = `A twin keeps its state in step with the asset it mirrors, within a second [@${SYNC}].`;
const SHORT = "Annealers run.";
const LINES = [BEFORE, OWN, ...NEXT, "The end."];

const lined = (first: string, later: string) => LINES.map((line, index) => (index ? later : first) + line).join("\n");
const PLAIN = lined("", "");
const LIST = lined("- ", "  ");
const QUOTE = lined("> ", "> ");
const plain = (text: string | null) => text!.replace(/\n[ >]*/g, " ");

function editor(text: string) {
  const parent = document.createElement("div");
  document.body.append(parent);
  const made = createEditor(parent, text, "markdown", undefined, () => undefined);
  return { made, view: EditorView.findFromDOM(parent.querySelector(".cm-editor") as HTMLElement)! };
}

const nextIn = (text: string) => NEXT.join(/\n[ >]*/.exec(text)![0]);

function track(made: Editor, text: string, taken = false): void {
  made.track("Feedback", [{ id: "own", line: 2, span: spanOf(OWN, text), taken }]);
  made.track("Sources", [
    { id: "before", line: 1, span: spanOf(BEFORE, text) },
    { id: "next", line: 3, span: spanOf(nextIn(text), text) },
  ]);
}

const others = (made: Editor) => ["before", "next"].flatMap((id) => [made.unsaved("Sources", id), made.saved("Sources", id)]);
const still = (made: Editor) => [made.reads("Sources", "before", BEFORE), made.reads("Sources", "next", NEXT.join(" "))];
const own = (made: Editor) => ({ holds: made.holds("Feedback", "own"), unsaved: made.unsaved("Feedback", "own"), words: plain(made.claim("Feedback", "own")) });
const SAME = [false, false, false, false];
const TAKEN = { holds: true, unsaved: true, words: LONG };
const ASIDE = { holds: false, unsaved: false, words: OWN };

describe.each([
  ["a paragraph", PLAIN],
  ["a list item", LIST],
  ["a block quote", QUOTE],
])("a wrap in %s", (_, text) => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  function accepted() {
    const { made, view } = editor(text);
    track(made, text);
    expect(made.replaceClaim("Feedback", "own", OWN, LONG)).toBe(true);
    expect(made.claim("Feedback", "own")).toContain("\n");
    return { made, view };
  }

  it("leaves the sentences beside it as they were, through Undo, Redo and a Save", () => {
    const { made, view } = accepted();
    for (const [step, now] of [[() => true, TAKEN], [undo, ASIDE], [redo, TAKEN], [undo, ASIDE], [redo, TAKEN]] as const) {
      step(view);
      expect([others(made), still(made), own(made)]).toEqual([SAME, [true, true], now]);
    }
    made.markBase(false);
    expect([others(made), made.unsaved("Feedback", "own"), made.saved("Feedback", "own")]).toEqual([SAME, false, true]);
    undo(view);
    expect(made.text()).toBe(text);
    expect([others(made), still(made)]).toEqual([SAME, [true, true]]);
    expect([made.holds("Feedback", "own"), made.unsaved("Feedback", "own")]).toEqual([false, true]);
  });

  it("leaves them so in an editor opened again, and where the new words stand is known there", () => {
    const { made } = accepted();
    const again = editor(made.text()).made;
    again.markBase(made.base()!);
    track(again, text, true);
    expect(again.claim("Feedback", "own")).toBe(made.claim("Feedback", "own"));
    expect([others(again), still(again), own(again)]).toEqual([SAME, [true, true], TAKEN]);
  });

  it("finds a sentence cut and put back beside an edit not saved, in an editor opened again", () => {
    const { made, view } = editor(text);
    track(made, text);
    view.dispatch({ changes: { from: 0, insert: "An edit elsewhere. " } });
    const whole = made.claim("Sources", "next")!;
    const from = made.text().indexOf(whole);
    view.dispatch({ changes: { from, to: from + whole.length }, annotations: isolateHistory.of("full") });
    undo(view);
    const again = editor(made.text()).made;
    again.markBase(made.base()!);
    track(again, text);
    expect([again.claim("Sources", "next"), again.unsaved("Sources", "next")]).toEqual([whole, false]);
    view.dispatch({ changes: { from, to: from + whole.length } });
    const gone = editor(made.text()).made;
    gone.markBase(made.base()!);
    track(gone, text);
    expect(gone.unsaved("Sources", "next")).toBe(true);
  });

  it("follows two replacements in one paragraph, each undone alone or both at once", () => {
    for (const apart of [true, false]) {
      const { made, view } = accepted();
      if (apart) view.dispatch({ annotations: isolateHistory.of("full") });
      expect(made.replaceClaim("Sources", "next", NEXT.join(" "), SHORT)).toBe(true);
      const both = made.text();
      const two = undoDepth(view.state) === 2;
      expect(two || !apart).toBe(true);
      expect([made.holds("Sources", "next"), plain(made.claim("Sources", "next")), own(made)]).toEqual([true, SHORT, TAKEN]);
      const again = editor(both).made;
      again.markBase(made.base()!);
      track(again, text, true);
      expect([own(again), plain(again.claim("Sources", "next")), again.unsaved("Sources", "before")]).toEqual([TAKEN, SHORT, false]);
      undo(view);
      expect([made.holds("Sources", "next"), others(made), still(made)]).toEqual([false, SAME, [true, true]]);
      expect(own(made)).toEqual(two ? TAKEN : ASIDE);
      if (two) undo(view);
      expect([made.text(), own(made), others(made)]).toEqual([text, ASIDE, SAME]);
      if (two) redo(view);
      redo(view);
      expect([made.text(), own(made), made.holds("Sources", "next"), plain(made.claim("Sources", "next"))]).toEqual([both, TAKEN, true, SHORT]);
    }
  });
});

describe("spaces and line breaks in a tracked sentence", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  const typed = (text: string, at: string, insert: string) => {
    const { made, view } = editor(text);
    track(made, text);
    const from = made.text().indexOf(at);
    view.dispatch({ changes: { from, insert } });
    const now = made.unsaved("Sources", "next");
    undo(view);
    return [now, made.unsaved("Sources", "next")];
  };

  it("are no edit as one more space, one line break, or a line put before it", () => {
    expect([typed(PLAIN, "schedule", " "), typed(PLAIN, "schedule", "\n"), typed(PLAIN, "Factories", "\n\n")]).toEqual(Array(3).fill([false, false]));
    expect(typed(QUOTE, "Factories", "\n> ")).toEqual([false, false]);
  });

  it("are an edit as two spaces before a line break, which Markdown keeps as a break", () => {
    expect([typed(PLAIN, "schedule", " \n"), typed(QUOTE, "schedule", " \n> ")]).toEqual(Array(2).fill([true, false]));
  });

  it("are an edit as a blank line or another quote mark, until it is undone", () => {
    expect([typed(PLAIN, "schedule", "\n\n"), typed(QUOTE, "schedule", "\n>\n> "), typed(PLAIN, "schedule", "\n> "), typed(PLAIN, "Factories", "> "), typed(QUOTE, "schedule", "\n")]).toEqual(Array(5).fill([true, false]));
  });
});
