import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { keyOf } from "@/cards/sources/context";
import { readSpans } from "@/cards/readSpans";
import type { CardRow, CardType } from "@/cards/types";
import { editAnchor } from "@/editor/anchor";
import { createEditor, type Editor } from "@/editor/codemirror";

import { OVERVIEW, SYNC } from "./corpus-data";
import { CARDS, DRAFT, spanOf, TEXT } from "./sources-data";
import { opened, setUp, tearDown, view } from "./sources-dom";
import { settle } from "./landing-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(),
  unacceptSources: vi.fn(),
}));

const STEP = `A twin keeps its state in step with the asset [@${SYNC}].`;
const MIRROR = "Digital twins mirror a physical asset";

function editor() {
  const parent = document.createElement("div");
  document.body.append(parent);
  const made = createEditor(parent, TEXT, "markdown", undefined, () => undefined);
  return { made, view: EditorView.findFromDOM(parent.querySelector(".cm-editor") as HTMLElement)! };
}

const typeOf = (name: string, tracked?: boolean) => ({ name, tracked }) as CardType;
const ROW: CardRow = { id: "one", line: 4, worst: 1 };
const selected = () => view().state.sliceDoc(view().state.selection.main.from, view().state.selection.main.to);

describe("the editor tracks each card type's sentences apart", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("keeps one owner's rows placed when another owner's are tracked, even under the same id", () => {
    const { made, view: shown } = editor();
    made.track("Sources", [{ id: "one", line: 4, span: spanOf(STEP) }]);
    made.track("Uncited", [{ id: "one", line: 3, span: spanOf(`${MIRROR} [@${OVERVIEW}].`) }]);
    expect(made.placeTracked("Sources", "one").from).toBe(TEXT.indexOf(STEP));
    expect(made.placeTracked("Uncited", "one").from).toBe(TEXT.indexOf(MIRROR));
    shown.dispatch({ changes: { from: TEXT.indexOf("keeps"), insert: "always " } });
    expect([made.unsaved("Sources", "one"), made.unsaved("Uncited", "one")]).toEqual([true, false]);
    made.track("Uncited", []);
    expect(made.unsaved("Sources", "one")).toBe(true);
    expect(made.placeTracked("Uncited", "one")).toEqual({ from: 0, top: 0 });
    made.selectClaim("Sources", "one");
    expect(shown.state.sliceDoc(shown.state.selection.main.from, shown.state.selection.main.to)).toBe(STEP.replace("keeps", "always keeps"));
  });

  it("anchors a tracked type by its tracked span and any other by its own mark", () => {
    const place = vi.fn(() => ({ from: 3, top: 30 }));
    const placeTracked = vi.fn(() => ({ from: 7, top: 70 }));
    const made = { place, placeTracked } as unknown as Editor;
    expect(editAnchor(made, ROW, typeOf("Uncited", true))).toEqual({ top: 70, at: 7 });
    expect(placeTracked).toHaveBeenCalledWith("Uncited", "one");
    expect(editAnchor(made, ROW, typeOf("Style"))).toEqual({ top: 30, at: 3 });
    expect(place).toHaveBeenCalledWith("one");
  });
});

describe("Read view tracks each card type's lines apart", () => {
  it("keeps one owner's lines when another's are tracked, and hands a claim on with its type", () => {
    const rephrase = vi.fn();
    const { spans, lineOf, revision } = readSpans(rephrase);
    spans.track("Sources", [{ id: "one", line: 4, span: spanOf(STEP) }]);
    spans.track("Uncited", [{ id: "one", line: 9, span: null }]);
    expect(revision.value).toBe(2);
    expect([lineOf(ROW, typeOf("Sources")), lineOf(ROW, typeOf("Uncited"))]).toEqual([4, 9]);
    expect([spans.saved("Sources", "one"), spans.saved("Uncited", "one"), spans.unsaved("Sources", "one")]).toEqual([false, true, false]);
    spans.track("Uncited", []);
    expect(lineOf(ROW, typeOf("Sources"))).toBe(4);
    spans.selectClaim("Uncited", "one");
    expect(rephrase).toHaveBeenCalledWith({ type: "Uncited", id: "one" });
  });
});

describe("a claim Read view hands to Edit view", () => {
  beforeEach(setUp);
  afterEach(tearDown);

  const claim = (type: string) => ({ type, id: keyOf(CARDS.find((card) => card.citekey === SYNC)!) });

  it("is left alone by Sources when it is another type's", async () => {
    const claimed = vi.fn();
    await opened({ draft: DRAFT, claim: claim("Uncited"), onClaimed: claimed });
    await vi.waitFor(() => expect(document.querySelector("[data-source-card]")).not.toBeNull());
    await settle();
    expect(claimed).not.toHaveBeenCalled();
    expect(view().state.selection.main.empty).toBe(true);
  });

  it("is taken by Sources when it is a Source card's", async () => {
    const claimed = vi.fn();
    await opened({ draft: DRAFT, claim: claim("Sources"), onClaimed: claimed });
    await vi.waitFor(() => expect(claimed).toHaveBeenCalled());
    await vi.waitFor(() => expect(selected()).toBe(STEP));
  });
});
