import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { buffers } from "@/editor/buffers";
import { createEditor } from "@/editor/codemirror";
import DraftEditor from "@/editor/DraftEditor.vue";
import { styleFindings } from "@/editor/findings";
import { useConsoleStore } from "@/stores/console";

import { answer } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { CONFIRMED, DRAFT, ENVELOPE, GATE, ROW, style, TEXT } from "./style-cards-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;
function server(writes: Record<string, () => Promise<unknown>> = {}) {
  const fetcher = vi.fn((path: string) => {
    const planned = writes[path.split("?")[0]!];
    if (planned) return planned();
    if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text: TEXT, expect: "e".repeat(64) });
    if (path === "/api/draft/text") return answer({ draft: DRAFT, expect: "f".repeat(64), snapshot: null, gate: GATE, agent_bound: false });
    if (path.startsWith("/api/draft/style?")) return answer(style());
    if (path === "/api/confirm") return answer(CONFIRMED);
    if (path === "/api/draft/style/dismiss") return answer({ payload: { ...ENVELOPE, verb: "draft style dismiss", draft: DRAFT, dismissed: { id: "w.0001", ...ROW } }, snapshot: null, gate: null });
    if (path === "/api/draft/style/restore") return answer({ payload: { ...ENVELOPE, verb: "draft style restore", draft: DRAFT, restored: { id: "p.0001", ...ROW } }, snapshot: null, gate: null });
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

function sent(fetcher: ReturnType<typeof server>, path: string): unknown[] {
  const calls = fetcher.mock.calls as unknown as [string, RequestInit][];
  return calls.filter(([found]) => found === path).map(([, init]) => JSON.parse(String(init.body)));
}

async function opened() {
  await mountWithApp(DraftEditor, { draft: DRAFT });
  await vi.waitFor(() => expect(document.querySelectorAll("[data-style-card]").length).toBeGreaterThan(0));
}

function view(): EditorView {
  return EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
}

function card(id: string): HTMLElement {
  return document.querySelector(`[data-style-card="${id}"]`) as HTMLElement;
}

function button(within: ParentNode, name: string): HTMLButtonElement | undefined {
  return [...within.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent?.trim() === name);
}

async function open(id: string): Promise<HTMLElement> {
  (card(id).querySelector("[data-row-toggle]") as HTMLButtonElement).click();
  await settle();
  return card(id);
}

function chips(): string[] {
  return [...document.querySelectorAll(`[aria-label="Style"] [data-chip]`)].map((found) => found.textContent!.trim().replace(/\s+/g, " "));
}

function shown(): string[] {
  return [...document.querySelectorAll("[data-style-card]")].map((found) => found.getAttribute("data-style-card")!);
}

describe("style findings beside the draft", () => {
  beforeEach(() => {
    sessionStorage.setItem("chitragupta.token", "t");
    vi.stubGlobal("innerWidth", 1440);
    client.adoptToken(window);
  });

  afterEach(() => {
    unmountAll();
    buffers.clear();
    localStorage.clear();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("underlines each live span by severity, a card each in the draft's order, and filters them by chip", async () => {
    server();
    await opened();
    expect(document.querySelector(".cm-style-warning")?.textContent).toBe("Obviously");
    expect(document.querySelector(".cm-style-error")?.textContent).toBe("twin");
    expect(document.querySelector(".cm-style-suggestion")?.textContent).toBe("utilize");
    expect(chips()).toEqual(["All 4", "Errors 1", "Warnings 2", "Suggestions 1", "Dismissed 2"]);
    expect(shown()).toEqual(["s.0001", "d.0001", "c.0001", "w.0001"]);
    expect(card("d.0001").textContent).toContain("warningDefectMarkersline 2");
    expect((await open("s.0001")).textContent).toContain("Spelling says.");
    button(card("s.0001"), "Edit here")!.click();
    expect(view().state.sliceDoc(view().state.selection.main.from, view().state.selection.main.to)).toBe("twin");
    (document.querySelector('[data-chip="error"]') as HTMLButtonElement).click();
    await settle();
    expect(shown()).toEqual(["s.0001"]);
    (document.querySelector('[data-chip="suggestion"]') as HTMLButtonElement).click();
    await settle();
    expect(shown()).toEqual(["w.0001"]);
    (document.querySelector('[data-chip="dismissed"]') as HTMLButtonElement).click();
    await settle();
    expect(shown()).toEqual(["p.0001", "z.0001"]);
    expect(card("z.0001").textContent).toContain("whole draft");
    await open("p.0001");
    expect(card("p.0001").textContent).toContain("dismissed 2026-12-01");
    expect(button(card("p.0001"), "Restore")).toBeDefined();
    expect(document.querySelector('[data-chip="dismissed"]')?.getAttribute("aria-pressed")).toBe("true");
  });

  it("splices the core's edit into the buffer, greys the card until the save's style run, and maps the others through it", async () => {
    server();
    await opened();
    button(card("d.0001"), "Delete “Obviously”")!.click();
    await settle();
    expect(view().state.doc.toString()).toBe("# T\n😀 The twin is comprised of parts.\nWe utilize it.\n");
    expect(card("d.0001").hasAttribute("data-fixed")).toBe(true);
    expect(card("d.0001").textContent).toContain("fixed, save to re-check");
    expect(button(card("d.0001"), "Delete “Obviously”")).toBeUndefined();
    expect(document.body.textContent).toContain("Unsaved changes");
    button(card("c.0001"), "Replace with “comprises”")!.click();
    await settle();
    expect(view().state.doc.toString()).toBe("# T\n😀 The twin comprises parts.\nWe utilize it.\n");
    (document.querySelector("[data-editor-save]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector("[data-fixed]")).toBeNull());
    expect(document.body.textContent).toContain("Saved on disk");
  });

  it("disables Fix once the words inside the span are edited, offering Edit here instead", async () => {
    server();
    await opened();
    await open("w.0001");
    expect(button(card("w.0001"), "Replace with “use”")!.disabled).toBe(false);
    expect(button(card("w.0001"), "Replace with “employ”")).toBeDefined();
    expect(button(card("w.0001"), "Edit here")).toBeUndefined();
    const at = TEXT.indexOf("utilize") + 2;
    view().dispatch({ changes: { from: at, insert: "x" } });
    await settle();
    expect(button(card("w.0001"), "Replace with “use”")!.disabled).toBe(true);
    button(card("w.0001"), "Edit here")!.click();
    const { from, to } = view().state.selection.main;
    expect(view().state.sliceDoc(from, to)).toBe("utxilize");
  });

  it("dismisses with a reason by asking the confirmation and posting the write back to back", async () => {
    const fetcher = server();
    await opened();
    await open("w.0001");
    button(card("w.0001"), "Dismiss here")!.click();
    await settle();
    expect(card("w.0001").textContent).toContain("kept in dossier; returns if this sentence changes");
    button(card("w.0001"), "Cancel")!.click();
    await settle();
    expect(card("w.0001").querySelector("input")).toBeNull();
    button(card("w.0001"), "Dismiss here")!.click();
    await settle();
    const input = card("w.0001").querySelector("input")!;
    input.value = " house usage ";
    input.dispatchEvent(new Event("input"));
    button(card("w.0001"), "Dismiss")!.click();
    await vi.waitFor(() => expect(card("w.0001")).toBeNull());
    expect(sent(fetcher, "/api/confirm")).toEqual([{ route: "/api/draft/style/dismiss", body: { draft: DRAFT, id: "w.0001", reason: "house usage" } }]);
    expect(sent(fetcher, "/api/draft/style/dismiss")).toEqual([{ draft: DRAFT, id: "w.0001", reason: "house usage", expect: "e".repeat(64) }]);
    expect(document.querySelector(".cm-style-suggestion")).toBeNull();
    expect(chips()).toEqual(["All 3", "Errors 1", "Warnings 2", "Suggestions 0", "Dismissed 3"]);
    expect(useConsoleStore().entries.map((entry) => entry.failed)).toEqual([false]);
    (document.querySelector('[data-chip="dismissed"]') as HTMLButtonElement).click();
    await settle();
    expect((await open("w.0001")).textContent).toContain("dismissed 2026-12-14: house usage");
  });

  it("restores a dismissed finding the same way, underlining it again", async () => {
    const fetcher = server();
    await opened();
    (document.querySelector('[data-chip="dismissed"]') as HTMLButtonElement).click();
    await settle();
    button(card("p.0001"), "Restore")!.click();
    await vi.waitFor(() => expect(card("p.0001")).toBeNull());
    expect(sent(fetcher, "/api/draft/style/restore")).toEqual([{ draft: DRAFT, id: "p.0001", expect: "e".repeat(64) }]);
    expect(chips()[0]).toBe("All 5");
    expect(document.querySelectorAll(".cm-style-suggestion")).toHaveLength(2);
  });

  it("dismisses with no reason, and says a refused write on its card", async () => {
    const fetcher = server({ "/api/draft/style/dismiss": () => answer({ refusal: { reason: "usage", message: "No dossier to record a dismissal in.", exit_code: 2 } }, 400) });
    await opened();
    await open("d.0001");
    button(card("d.0001"), "Dismiss here")!.click();
    await settle();
    button(card("d.0001"), "Dismiss")!.click();
    await vi.waitFor(() => expect(card("d.0001").querySelector('[role="alert"]')?.textContent).toBe("No dossier to record a dismissal in."));
    expect(sent(fetcher, "/api/confirm")).toEqual([{ route: "/api/draft/style/dismiss", body: { draft: DRAFT, id: "d.0001" } }]);
    expect(useConsoleStore().entries.map((entry) => entry.failed)).toEqual([true]);
    unmountAll();
    server({ "/api/confirm": () => Promise.reject(new TypeError("network")) });
    await opened();
    (document.querySelector('[data-chip="dismissed"]') as HTMLButtonElement).click();
    await settle();
    button(card("p.0001"), "Restore")!.click();
    await vi.waitFor(() => expect(card("p.0001").querySelector('[role="alert"]')?.textContent).toBe("The server is not answering."));
  });

  it("puts the cards in a right-hand margin level with their lines on a wide editor, moving with its scroll", async () => {
    const observer = stubResizeObserver();
    vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(50);
    server();
    await opened();
    observer.resize(document.querySelector("[data-editor]")!.parentElement!, 1000);
    await vi.waitFor(() => expect(document.querySelector("[data-cards][data-wide]")).not.toBeNull());
    await settle();
    const groups = [...document.querySelectorAll<HTMLElement>("[data-card-group]")];
    expect(groups.map((group) => group.querySelectorAll("[data-style-card]").length)).toEqual([4]);
    expect(parseFloat(groups[0]!.style.top)).toBeGreaterThan(0);
    const scroller = document.querySelector(".cm-scroller") as HTMLElement;
    scroller.scrollTop = 30;
    scroller.dispatchEvent(new Event("scroll"));
    await settle();
    expect((document.querySelector('[aria-label="Cards"]') as HTMLElement).style.transform).toBe("translateY(-30px)");
  });

  it("keeps the spans it shows when the text was typed over before the style run answered", async () => {
    let release: (value: unknown) => void = () => undefined;
    server({ "/api/draft/style": () => new Promise((done) => (release = done)) });
    await mountWithApp(DraftEditor, { draft: DRAFT });
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    view().dispatch({ changes: { from: 0, insert: "x" } });
    release(await answer(style()));
    await settle();
    expect(document.querySelector("[data-style-card]")).toBeNull();
  });

  it("leaves the text alone when asked to fix a span that no longer reads as its match", () => {
    const parent = document.body.appendChild(document.createElement("div"));
    const editor = createEditor(parent, TEXT, "markdown", undefined, () => undefined);
    editor.mark(styleFindings(style() as never, TEXT));
    const at = TEXT.indexOf("utilize");
    view().dispatch({ changes: { from: at, to: at + 1, insert: "U" } });
    const [use] = styleFindings(style() as never, TEXT).find((found) => found.id === "w.0001")!.choices!;
    editor.applyFix("w.0001", "utilize", use!);
    expect(editor.text()).toBe(TEXT.replace("utilize", "Utilize"));
    editor.destroy();
  });

  it("disables a fix once the text its edit widens over changes, though the words themselves still read", async () => {
    server();
    await opened();
    const at = TEXT.indexOf("the twin");
    view().dispatch({ changes: { from: at, to: at + 1, insert: "a" } });
    await settle();
    expect(button(card("d.0001"), "Delete “Obviously”")!.disabled).toBe(true);
    await open("d.0001");
    expect(button(card("d.0001"), "Edit here")).toBeDefined();
    button(card("d.0001"), "Delete “Obviously”")!.click();
    expect(view().state.doc.toString()).toContain("Obviously ahe twin");
  });

  it("clears the cards when Discard loads the saved file again, until the style run over it answers", async () => {
    let calls = 0;
    server({ "/api/draft/style": () => (calls++ ? new Promise(() => undefined) : answer(style())) });
    await opened();
    view().dispatch({ changes: { from: 0, insert: "x" } });
    await settle();
    (document.querySelector("[data-discard]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector("[data-discard-confirm]")).not.toBeNull());
    (document.querySelector("[data-discard-confirm]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector("[data-style-card]")).toBeNull());
    expect(document.querySelector(".cm-style-warning")).toBeNull();
  });
});
