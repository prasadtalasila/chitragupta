import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { buffers } from "@/editor/buffers";
import DraftEditor from "@/editor/DraftEditor.vue";

import { answer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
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
    expect(card("d.0001").textContent).toContain("DefectMarkers says.fixed, save to re-check");
    await chip("dismissed", "Style");
    (card("p.0001").querySelector("[data-row-toggle]") as HTMLButtonElement).click();
    await settle();
    button(card("p.0001"), "Restore")!.click();
    await vi.waitFor(() => expect(card("p.0001")).toBeNull());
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
});
