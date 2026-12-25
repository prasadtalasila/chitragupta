import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import { useLayoutStore } from "@/stores/layout";
import { useStepsStore } from "@/stores/steps";
import DraftDocument from "@/workspace/DraftDocument.vue";
import type { Mode } from "@/workspace/modes";

import { withToken } from "./agent-server";
import { answer, ledgerAnswer, SYNC } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { DRAFT, GATE, stepsAnswer, stepsEntry } from "./steps-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;
const TEXT = "# Twins\n\nOne.\n\nTwo.\n";
const FAILING = { ...GATE, files: [{ path: DRAFT, ok: false, citations: 1, unknown: [{ line: 3, citekey: SYNC, status: null }], outside: null, said: "1 of 1 citations is not a parsed paper in your corpus: sample_dt_sync_2023" }] };

type Plan = { text?: () => Promise<unknown>; file?: () => Promise<unknown>; steps?: () => Promise<unknown> };

function serve(plan: Plan = {}) {
  const fetcher = vi.fn((path: string) => {
    if (path.startsWith("/api/corpus/")) return answer(ledgerAnswer(path));
    if (path.startsWith("/api/draft/text?")) return plan.text ? plan.text() : answer({ draft: DRAFT, text: TEXT, expect: "e".repeat(64) });
    if (path === "/api/draft/text") return answer({ draft: DRAFT, expect: "f".repeat(64), snapshot: null, gate: FAILING, agent_bound: false });
    if (path.startsWith("/api/draft/dossier/status?")) return plan.steps ? plan.steps() : new Promise(() => undefined);
    if (path.startsWith("/api/draft/style")) return answer({ command: "c", version: "1", notes: [], verb: "draft style", notice: "n", view: "live", warnings: [], drafts: [] });
    if (path === "/api/draft/dossier/file") return answer({ draft: DRAFT, name: "scope.md", expect: "f".repeat(64), snapshot: null, agent_bound: false });
    if (path.startsWith("/api/draft/dossier/file?")) return plan.file ? plan.file() : answer({ draft: DRAFT, name: "scope.md", text: "# Scope\n", expect: "e".repeat(64), editable: true });
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  withToken();
  observer = stubResizeObserver();
});
afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

async function documentAt(start: Mode, props: Record<string, unknown> = {}, width = 1200, shell = 1440) {
  const mode = ref<Mode>(start);
  const saved = vi.fn();
  const slot = vi.fn();
  const mounted = await mountWithApp({
    setup: () => () =>
      h(DraftDocument, { draft: DRAFT, mode: mode.value, ...props, onMode: (next: Mode) => (mode.value = next), onSaved: saved }, { toolbar: (found: { fits: boolean }) => (slot(found.fits), h("p", { "data-slot-fits": String(found.fits) })) }),
  });
  const layout = useLayoutStore();
  layout.setScreen("draft");
  layout.setWidth(shell);
  observer.resize(document.querySelector("[data-document]")!.parentElement!, width);
  await settle();
  return { ...mounted, mode, saved, slot };
}

function side(name: "edit" | "read"): HTMLElement | null {
  return document.querySelector<HTMLElement>(`[data-${name}-side]`);
}

function shown(element: HTMLElement | null): boolean {
  return element !== null && element.style.display !== "none";
}

describe("the draft document", () => {
  it("opens in Read with the saved text, loads no editor until Edit, and keeps the editor's text across a switch", async () => {
    serve();
    const { mode } = await documentAt("read");
    await vi.waitFor(() => expect(side("read")?.querySelector("h1")?.textContent).toBe("Twins"));
    expect(side("edit")).toBeNull();
    expect(document.querySelector("[data-slot-fits]")?.getAttribute("data-slot-fits")).toBe("true");
    mode.value = "edit";
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    expect(shown(side("read"))).toBe(false);
    const view = EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
    view.dispatch({ changes: { from: 0, insert: "Mine. " } });
    mode.value = "read";
    await settle();
    expect(shown(side("edit"))).toBe(false);
    mode.value = "edit";
    await settle();
    expect(EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!.state.doc.toString()).toBe(`Mine. ${TEXT}`);
  });

  it("says the gate's answer once Edit saves, for the steps it changed to be read again", async () => {
    serve();
    const { saved } = await documentAt("edit");
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!.dispatch({ changes: { from: 0, insert: `See [@${SYNC}].\n\n` } });
    (document.querySelector("[data-editor-save]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(saved).toHaveBeenCalledWith(FAILING));
  });

  it("marks the citekeys the steps' gate does not know as the draft opens, and follows each later answer", async () => {
    const failing = stepsEntry({ gate: { path: DRAFT, ok: false, citations: 1, unknown: [{ line: 3, citekey: SYNC, status: null }], outside: null, said: "1 of 1 citations is not a parsed paper in your corpus: sample_dt_sync_2023" } });
    const fetcher = serve({ text: () => answer({ draft: DRAFT, text: `# Twins\n\nSee [@${SYNC}].\n`, expect: "e".repeat(64) }), steps: () => answer(stepsAnswer(failing)) });
    await documentAt("read");
    await vi.waitFor(() => expect(side("read")?.querySelector(`[data-citekey="${SYNC}"]`)?.hasAttribute("data-unknown")).toBe(true));
    expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/dossier/status?"))).toHaveLength(1);
    useStepsStore().drafts[DRAFT] = { state: "ready", entry: stepsEntry({ gate: { path: DRAFT, ok: true, citations: 1, unknown: [], outside: null, said: "The one citation is in your corpus." } }), problem: null };
    await vi.waitFor(() => expect(side("read")?.querySelector(`[data-citekey="${SYNC}"]`)?.hasAttribute("data-unknown")).toBe(false));
  });

  it("asks for no steps, and marks nothing, in one of the dossier's files", async () => {
    const fetcher = serve();
    await documentAt("read", { name: "scope.md" });
    await vi.waitFor(() => expect(side("read")?.querySelector("h1")?.textContent).toBe("Scope"));
    expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/dossier/status?"))).toHaveLength(0);
  });

  it("goes to Edit at a block's line on a double-click, and back to Read on Esc with nothing unsaved", async () => {
    serve();
    const { mode } = await documentAt("read");
    await vi.waitFor(() => expect(side("read")?.querySelector("h1")).not.toBeNull());
    side("read")!.querySelectorAll("p")[1]!.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    expect(mode.value).toBe("edit");
    const view = EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
    await vi.waitFor(() => expect(view.state.doc.lineAt(view.state.selection.main.head).number).toBe(5));
    const content = document.querySelector(".cm-content")!;
    content.dispatchEvent(new KeyboardEvent("keydown", { key: "a", bubbles: true }));
    expect(mode.value).toBe("edit");
    view.dispatch({ changes: { from: 0, insert: "x" } });
    await settle();
    content.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    expect(mode.value).toBe("edit");
    view.dispatch({ changes: { from: 0, to: 1, insert: "" } });
    (document.querySelector("[data-editor-save]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Saved on disk"));
    content.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    expect(mode.value).toBe("read");
  });

  it("puts Edit and Read side by side when two halves fit, keeping their scroll together", async () => {
    serve();
    await documentAt("split");
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    await vi.waitFor(() => expect(side("read")?.querySelector("h1")).not.toBeNull());
    expect(document.querySelector("[data-document]")?.className).toContain("grid-cols-2");
    expect([shown(side("edit")), shown(side("read"))]).toEqual([true, true]);
    expect(document.querySelector('[role="tablist"]')).toBeNull();
    const read = side("read")!.querySelector<HTMLElement>("[data-read]")!;
    const blocks = [...read.querySelectorAll<HTMLElement>(":scope > [data-line]")];
    blocks.forEach((block, index) => vi.spyOn(block, "offsetTop", "get").mockReturnValue(40 + index * 40));
    const lines = vi.spyOn(EditorView.prototype, "lineBlockAt");
    document.querySelector(".cm-scroller")!.dispatchEvent(new Event("scroll"));
    expect(read.scrollTop).toBe(40);
    read.dispatchEvent(new Event("scroll"));
    expect(lines).not.toHaveBeenCalled();
    await new Promise((done) => requestAnimationFrame(done));
    await new Promise((done) => requestAnimationFrame(done));
    read.dispatchEvent(new Event("scroll"));
    expect(lines).not.toHaveBeenCalled();
    await new Promise((done) => setTimeout(done, 200));
    read.dispatchEvent(new Event("scroll"));
    expect(lines).not.toHaveBeenCalled();
    blocks[1]!.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    const view = EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
    await vi.waitFor(() => expect(view.state.doc.lineAt(view.state.selection.main.head).number).toBe(3));
  });

  it("makes Edit and Read two tabs where the halves do not fit, and on the medium tier, and keeps a Read scroll its own", async () => {
    serve();
    const { slot } = await documentAt("split", {}, 700);
    expect(slot).toHaveBeenLastCalledWith(false);
    expect([...document.querySelectorAll('[role="tab"]')].map((found) => found.textContent)).toEqual(["Edit", "Read"]);
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    expect([shown(side("edit")), shown(side("read"))]).toEqual([true, false]);
    const read = [...document.querySelectorAll<HTMLElement>('[role="tab"]')][1]!;
    read.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect([shown(side("edit")), shown(side("read"))]).toEqual([false, true]);
    unmountAll();
    serve();
    await documentAt("split", {}, 1000, 1000);
    expect(document.querySelector('[role="tablist"]')).not.toBeNull();
    unmountAll();
    serve();
    await documentAt("read");
    await vi.waitFor(() => expect(side("read")?.querySelector("[data-read]")).not.toBeNull());
    side("read")!.querySelector("[data-read]")!.dispatchEvent(new Event("scroll"));
    expect(document.querySelector("[data-read]")!.scrollTop).toBe(0);
  });

  it("reads a TeX draft in the TeX view, and a dossier file through its route", async () => {
    serve({ text: () => answer({ draft: "content/drafts/dt-overview/trust-chapter.tex", text: "\\section{Trust}", expect: "e".repeat(64) }) });
    const { mode } = await documentAt("read", { draft: "content/drafts/dt-overview/trust-chapter.tex" });
    await vi.waitFor(() => expect(document.querySelector("[data-tex-read] .cm-content")).not.toBeNull());
    document.querySelector("[data-tex-read] .cm-scroller")!.dispatchEvent(new Event("scroll"));
    vi.spyOn(EditorView.prototype, "posAtCoords").mockReturnValueOnce(0);
    document.querySelector("[data-tex-read]")!.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    expect(mode.value).toBe("edit");
    unmountAll();
    const fetcher = serve();
    const { saved } = await documentAt("split", { name: "scope.md" });
    await vi.waitFor(() => expect(side("read")?.querySelector("h1")?.textContent).toBe("Scope"));
    expect(fetcher.mock.calls.some(([path]) => String(path).startsWith("/api/draft/dossier/file?draft="))).toBe(true);
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    (document.querySelector("[data-editor-save]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(saved).toHaveBeenCalledWith(null));
  });

  it("says why the text did not load, the server's silence, and reloads when asked", async () => {
    serve({ file: () => answer({ refusal: { reason: "not_found", message: "`outline.md` does not exist yet. Write the outline (`draft dossier skeleton`) creates it.", exit_code: 1 } }, 404) });
    await documentAt("read", { name: "outline.md" });
    expect(side("read")?.textContent).toContain("Write the outline (`draft dossier skeleton`) creates it.");
    unmountAll();
    serve({ text: () => new Promise(() => undefined) });
    await documentAt("read");
    expect(side("read")?.textContent).toContain("Loading the text…");
    unmountAll();
    let reads = 0;
    serve({ text: () => (reads++ ? answer({ draft: DRAFT, text: "# Again\n", expect: "e".repeat(64) }) : Promise.reject(new TypeError("network"))) });
    const exposed = ref<InstanceType<typeof DraftDocument> | null>(null);
    await mountWithApp({ setup: () => () => h(DraftDocument, { draft: DRAFT, mode: "read", ref: exposed }) });
    await settle();
    expect(document.body.textContent).toContain("The server is not answering.");
    await exposed.value!.reload();
    await vi.waitFor(() => expect(document.querySelector("[data-read] h1")?.textContent).toBe("Again"));
  });
});
