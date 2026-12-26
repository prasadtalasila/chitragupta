import { redo, undo, undoDepth } from "@codemirror/commands";
import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { fixesOf, forgetFixes, keepFix } from "@/cards/style/held";
import { buffers } from "@/editor/buffers";
import DraftEditor from "@/editor/DraftEditor.vue";

import { answer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { preferencesServer } from "./preferences-data";
import { chip } from "./sources-dom";
import { CONFIRMED, DRAFT, ENVELOPE, ROW, style, TEXT } from "./style-cards-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

function server() {
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text: TEXT, expect: "e".repeat(64) });
      if (path.startsWith("/api/draft/style?")) return answer(style());
      if (path === "/api/confirm") return answer(CONFIRMED);
      if (path === "/api/draft/style/restore") return answer({ payload: { ...ENVELOPE, verb: "draft style restore", draft: DRAFT, restored: { id: "p.0001", ...ROW } }, snapshot: null, gate: null });
      return new Promise(() => undefined);
    }),
  );
}

async function opened() {
  server();
  await mountWithApp(DraftEditor, { draft: DRAFT });
  await vi.waitFor(() => expect(document.querySelectorAll("[data-style-card]").length).toBeGreaterThan(0));
}

const card = (id: string) => document.querySelector(`[data-style-card="${id}"]`) as HTMLElement;
const button = (within: ParentNode, name: string) => [...within.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent?.trim() === name);

async function chord(): Promise<void> {
  window.dispatchEvent(new KeyboardEvent("keydown", { code: "Digit7", key: "&", ctrlKey: true, shiftKey: true, cancelable: true }));
  await settle();
}

function view(): EditorView {
  return EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
}

function pressGutter(): void {
  const dots = document.querySelector(".cm-card-dots")!;
  dots.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, clientY: 0 }));
}

describe("Style rows in the card panel", () => {
  beforeEach(() => {
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
    vi.stubGlobal("innerWidth", 1440);
  });

  afterEach(() => {
    unmountAll();
    buffers.clear();
    forgetFixes(DRAFT);
    localStorage.clear();
  });

  it("offers Dismiss as the quick action of a row with no single fix, opening its reason box in place", async () => {
    await opened();
    expect(button(card("s.0001"), "Dismiss")).toBeDefined();
    expect(button(card("w.0001"), "Dismiss")).toBeDefined();
    expect(button(card("d.0001"), "Delete “Obviously”")).toBeDefined();
    button(card("w.0001"), "Dismiss")!.click();
    await settle();
    expect(card("w.0001").querySelector("[data-row-toggle]")?.getAttribute("aria-expanded")).toBe("true");
    expect(card("w.0001").querySelector("input")).not.toBeNull();
    expect(card("w.0001").textContent).toContain("Wordiness says.");
  });

  it("fixes and restores from an opened row's detail as from #1479's card", async () => {
    await opened();
    (card("d.0001").querySelector("[data-row-toggle]") as HTMLButtonElement).click();
    await settle();
    button(card("d.0001"), "Delete “Obviously”")!.click();
    await settle();
    expect(card("d.0001").textContent).toContain("fixed, save to re-check");
    (card("d.0001").querySelector("[data-row-toggle]") as HTMLButtonElement).click();
    await settle();
    expect(card("d.0001").textContent).toContain("DefectMarkers says.");
    expect(card("d.0001").querySelectorAll("button")).toHaveLength(1);
    await chip("dismissed", "Style");
    (card("p.0001").querySelector("[data-row-toggle]") as HTMLButtonElement).click();
    await settle();
    button(card("p.0001"), "Restore")!.click();
    await vi.waitFor(() => expect(card("p.0001")).toBeNull());
  });

  it("folds with its count once its sentence is edited, wherever in it, and Undo brings it back", async () => {
    await opened();
    const header = () => document.querySelector("[data-cards-head] > div > span")!.textContent;
    const before = header();
    view().dispatch({ changes: { from: TEXT.indexOf("it."), insert: "now " } });
    await settle();
    expect(card("w.0001").textContent).toContain("edited · checked when you save");
    expect(card("w.0001").querySelectorAll("button")).toHaveLength(1);
    expect(card("s.0001").querySelector("[data-settled]")).toBeNull();
    expect(header()).not.toBe(before);
    undo(view());
    await settle();
    expect(card("w.0001").querySelector("[data-settled]")).toBeNull();
    expect(header()).toBe(before);
  });

  it("stays open beside a fix of the same sentence while its own words stand, and folds once they change", async () => {
    await opened();
    button(card("d.0001"), "Delete “Obviously”")!.click();
    await settle();
    expect(card("d.0001").querySelector("[data-settled]")!.textContent).toBe("fixed, save to re-check");
    expect([card("c.0001"), card("s.0001"), card("w.0001")].map((found) => found.querySelector("[data-settled]"))).toEqual([null, null, null]);
    const at = view().state.doc.toString().indexOf("comprised");
    view().dispatch({ changes: { from: at, insert: "not " } });
    await settle();
    expect(card("c.0001").querySelector("[data-settled]")).not.toBeNull();
    expect(card("s.0001").querySelector("[data-settled]")).toBeNull();
  });

  it("folds neither a dismissed finding nor one about the whole draft", async () => {
    await opened();
    await chip("dismissed", "Style");
    view().dispatch({ changes: { from: 2, insert: "New " } });
    await settle();
    expect([card("p.0001"), card("z.0001")].map((found) => found.querySelector("[data-settled]"))).toEqual([null, null]);
  });

  it("offers a fix again, and underlines its words again, once it is undone", async () => {
    await opened();
    const marked = () => [...document.querySelectorAll(".cm-style-warning")].map((found) => found.textContent);
    const before = marked();
    button(card("d.0001"), "Delete “Obviously”")!.click();
    await settle();
    expect(marked()).not.toContain("Obviously");
    undo(view());
    await settle();
    expect(marked()).toEqual(before);
    expect(card("d.0001").textContent).not.toContain("fixed");
    expect(button(card("d.0001"), "Delete “Obviously”")!.disabled).toBe(false);
    redo(view());
    await settle();
    expect(marked()).not.toContain("Obviously");
    expect(card("d.0001").textContent).toContain("fixed");
  });

  it("adds no step to Undo when a finding is restored", async () => {
    await opened();
    await chip("dismissed", "Style");
    (card("p.0001").querySelector("[data-row-toggle]") as HTMLButtonElement).click();
    await settle();
    button(card("p.0001"), "Restore")!.click();
    await vi.waitFor(() => expect(card("p.0001")).toBeNull());
    expect(undoDepth(view().state)).toBe(0);
  });

  it("keeps an open reason box open when its row moves to a card of its own", async () => {
    await opened();
    button(card("w.0001"), "Dismiss")!.click();
    await settle();
    const input = card("w.0001").querySelector("input")!;
    input.value = "house usage";
    input.dispatchEvent(new Event("input"));
    view().dispatch({ changes: { from: TEXT.indexOf("We utilize"), insert: "\n\n\n\n\n\n" } });
    await settle();
    expect(document.querySelectorAll("[data-card-group]")).toHaveLength(2);
    expect((card("w.0001").querySelector("input") as HTMLInputElement).value).toBe("house usage");
  });

  it("moves a dot with its words when unsaved edits shift the lines", async () => {
    await opened();
    await chord();
    pressGutter();
    await settle();
    expect(document.querySelector('[aria-label="Cards"]')).toBeNull();
    view().dispatch({ changes: { from: 0, to: TEXT.indexOf("\n") + 1 } });
    await settle();
    pressGutter();
    await settle();
    expect(document.querySelector('[aria-label="Cards"]')).not.toBeNull();
  });

  it("puts a dot beside each line with a row once Ctrl+Shift+7 hides the panel, and a click on a dot opens it again", async () => {
    await opened();
    await chord();
    expect(document.querySelector('[aria-label="Cards"]')).toBeNull();
    expect(document.querySelectorAll(".cm-card-dot")).toHaveLength(2);
    pressGutter();
    await settle();
    expect(document.querySelector('[aria-label="Cards"]')).toBeNull();
    await chord();
    await chip("dismissed", "Style");
    await chord();
    expect(document.querySelector('[aria-label="Cards"]')).not.toBeNull();
    document.querySelector<HTMLElement>("[data-cards-filters-toggle]")!.click();
    await settle();
    await chord();
    expect(document.querySelectorAll(".cm-card-dot")).toHaveLength(1);
    pressGutter();
    await settle();
    expect(document.querySelector('[aria-label="Cards"]')).not.toBeNull();
    expect(document.querySelectorAll(".cm-card-dot")).toHaveLength(0);
  });

  const press = async (selector: string) => {
    document.querySelector<HTMLElement>(selector)!.click();
    await settle();
  };
  const fix = async (id: string, name: string) => {
    button(card(id), name)!.click();
    await settle();
  };
  const ready = () => vi.waitFor(() => expect(document.querySelectorAll("[data-style-card]").length).toBeGreaterThan(0));
  const COMPRISES = { id: "c.0001", rule: "chitragupta.ComprisedOf", match: "is comprised of", replacement: "comprises" };
  const OBVIOUSLY = { id: "d.0001", rule: "chitragupta.DefectMarkers", match: "Obviously", replacement: "" };

  it("names the fixes in the Save by the rule's own words, once", async () => {
    const server = preferencesServer({ proposals: [] });
    await mountWithApp(DraftEditor, { draft: DRAFT });
    await ready();
    await fix("c.0001", "Replace with “comprises”");
    await fix("d.0001", "Delete “Obviously”");
    await press("[data-editor-save]");
    expect(server.sent("/api/draft/text")[0]!.fixed).toEqual([COMPRISES, OBVIOUSLY]);
    await press("[data-editor-save]");
    expect(server.sent("/api/draft/text")[1]).not.toHaveProperty("fixed");
  });

  it("keeps the fixes of a Save that fails for the next", async () => {
    const server = preferencesServer({ proposals: [], plans: { "/api/draft/text": () => Promise.reject(new TypeError("network")) } });
    await mountWithApp(DraftEditor, { draft: DRAFT });
    await ready();
    await fix("d.0001", "Delete “Obviously”");
    await press("[data-editor-save]");
    delete server.state.plans["/api/draft/text"];
    await press("[data-editor-save]");
    expect(server.sent("/api/draft/text").map((body) => body.fixed)).toEqual([[OBVIOUSLY], [OBVIOUSLY]]);
  });

  it("keeps the fixes across closing and opening the editor, and forgets them with the text on Discard", async () => {
    const server = preferencesServer({ proposals: [] });
    await mountWithApp(DraftEditor, { draft: DRAFT });
    await ready();
    await fix("d.0001", "Delete “Obviously”");
    unmountAll();
    await mountWithApp(DraftEditor, { draft: DRAFT, name: "scope.md" });
    unmountAll();
    await mountWithApp(DraftEditor, { draft: DRAFT });
    await vi.waitFor(() => expect(document.querySelector("[data-discard]")).not.toBeNull());
    expect(fixesOf(DRAFT)).toEqual([OBVIOUSLY]);
    await press("[data-discard]");
    await press("[data-discard-confirm]");
    await ready();
    expect(fixesOf(DRAFT)).toEqual([]);
    await press("[data-editor-save]");
    expect(server.sent("/api/draft/text")[0]).not.toHaveProperty("fixed");
  });

  it("leaves out a fix the server would refuse the whole Save for", () => {
    const over = "x".repeat(201);
    for (const wrong of [{ match: over }, { match: "a\nb" }, { match: " " }, { replacement: over }, { replacement: "a\rb" }, { match: "a\tb" }, { match: "a\u2028b" }]) keepFix(DRAFT, { ...COMPRISES, ...wrong });
    expect(fixesOf(DRAFT)).toEqual([]);
    for (let at = 0; at < 201; at++) keepFix(DRAFT, { ...COMPRISES, id: `c.${at}` });
    expect(fixesOf(DRAFT)).toHaveLength(200);
    keepFix(DRAFT, { ...COMPRISES, id: "c.200", replacement: "holds" });
    expect(fixesOf(DRAFT)).toHaveLength(200);
    expect(fixesOf(DRAFT).at(-1)!.replacement).toBe("holds");
  });
});
