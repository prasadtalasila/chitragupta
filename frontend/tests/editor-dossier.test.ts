import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import * as client from "@/api/client";
import { bufferKey, buffers } from "@/editor/buffers";
import DraftEditor from "@/editor/DraftEditor.vue";
import { useAgentStore } from "@/stores/agent";

import { answer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";

const DRAFT = "content/drafts/dt-overview/survey.md";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

function click(selector: string): void {
  (document.querySelector(selector) as HTMLButtonElement).click();
}

function shownText(): string {
  return EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!.state.doc.toString();
}

const SCOPE = "# Scope\n- genre: survey\n";
const MOVED_FILE = "This file changed on disk since you opened it, perhaps by the agent or in a terminal.";

function dossierServer(save: () => Promise<unknown>, read: () => Promise<unknown> = () => answer({ draft: DRAFT, name: "scope.md", text: SCOPE, expect: "e".repeat(64), editable: true })) {
  const fetcher = vi.fn((path: string) => {
    if (path.startsWith("/api/draft/dossier/file?")) return read();
    if (path === "/api/draft/dossier/file") return save();
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

describe("the editor on a dossier file", () => {
  beforeEach(() => {
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
  });

  afterEach(unmountAll);

  it("keeps no mark on selected words while the focus is elsewhere, as the draft's own editor does", async () => {
    dossierServer(() => new Promise(() => undefined));
    await mountWithApp(DraftEditor, { draft: DRAFT, name: "scope.md" });
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    expect(document.querySelector(".cm-held-layer")).toBeNull();
    unmountAll();
    vi.stubGlobal("fetch", vi.fn((path: string) => (path.startsWith("/api/draft/text?") ? answer({ draft: DRAFT, text: SCOPE, expect: "e".repeat(64) }) : new Promise(() => undefined))));
    await mountWithApp(DraftEditor, { draft: DRAFT });
    await vi.waitFor(() => expect(document.querySelector(".cm-held-layer")).not.toBeNull());
  });

  it("reads and saves the file through its own route, with no gate and no style check", async () => {
    const fetcher = dossierServer(() => answer({ draft: DRAFT, name: "scope.md", expect: "f".repeat(64), snapshot: null, agent_bound: false }));
    const saved = vi.fn();
    const dirty = vi.fn();
    await mountWithApp(DraftEditor, { draft: DRAFT, name: "scope.md", onSaved: saved, onDirty: dirty });
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    expect(document.querySelector('[aria-label="Editor for scope.md"]')).not.toBeNull();
    click("[data-editor-save]");
    await vi.waitFor(() => expect(saved).toHaveBeenCalledWith(SCOPE, null, "f".repeat(64)));
    const [, init] = fetcher.mock.calls.find(([path]) => path === "/api/draft/dossier/file")! as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ draft: DRAFT, name: "scope.md", text: SCOPE, expect: "e".repeat(64) });
    expect(fetcher.mock.calls.some(([path]) => String(path).startsWith("/api/draft/style"))).toBe(false);
    expect(dirty).toHaveBeenLastCalledWith(false);
    expect(document.body.textContent).not.toContain("The gate");
  });

  it("offers to tell a bound agent about a saved dossier file, naming the file", async () => {
    dossierServer(() => answer({ draft: DRAFT, name: "scope.md", expect: "f".repeat(64), snapshot: null, agent_bound: true }));
    await mountWithApp(DraftEditor, { draft: DRAFT, name: "scope.md" });
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    expect(document.body.textContent).not.toContain("has not been told");
    click("[data-editor-save]");
    await vi.waitFor(() => expect(document.body.textContent).toContain("The agent bound to this draft has not been told."));
    expect(document.body.textContent).not.toContain("The gate");
    [...document.querySelectorAll("button")].find((found) => found.textContent?.trim() === "Tell the agent")!.click();
    await vi.waitFor(() => expect(useAgentStore().draftText).toContain(`I edited scope.md in the dossier of ${DRAFT}`));
  });

  it("reads the file again on a moved file, for Compare", async () => {
    dossierServer(() => answer({ refusal: { reason: "changed", message: MOVED_FILE, exit_code: 1 } }, 409));
    await mountWithApp(DraftEditor, { draft: DRAFT, name: "scope.md" });
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    click("[data-editor-save]");
    await vi.waitFor(() => expect(document.querySelector("[data-moved]")).not.toBeNull());
  });

  it("names the Save that failed", async () => {
    dossierServer(() => answer({ detail: "boom" }, 500));
    await mountWithApp(DraftEditor, { draft: DRAFT, name: "scope.md" });
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    click("[data-editor-save]");
    await vi.waitFor(() => expect(document.querySelector('[role="alert"]')?.textContent).toBe("The Save failed (500: boom)."));
  });

  it("keeps unsaved text when taken down and gives it back, and goes to a line asked for before it loaded", async () => {
    dossierServer(() => new Promise(() => undefined));
    const shown = ref(true);
    const exposed = ref<{ goto(line: number): void; topLine(): number; scrollToLine(line: number): void } | null>(null);
    const scrolled = vi.fn();
    await mountWithApp({ setup: () => () => (shown.value ? h(DraftEditor, { draft: DRAFT, name: "scope.md", ref: exposed, onScrolled: scrolled }) : null) });
    exposed.value!.goto(2);
    expect(exposed.value!.topLine()).toBe(1);
    exposed.value!.scrollToLine(1);
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    const view = EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
    expect(view.state.doc.lineAt(view.state.selection.main.head).number).toBe(2);
    expect(exposed.value!.topLine()).toBe(1);
    exposed.value!.scrollToLine(2);
    document.querySelector(".cm-scroller")!.dispatchEvent(new Event("scroll"));
    expect(scrolled).toHaveBeenCalledOnce();
    view.dispatch({ changes: { from: 0, insert: "Mine. " } });
    await settle();
    shown.value = false;
    await settle();
    shown.value = true;
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    expect(EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!.state.doc.toString()).toBe(`Mine. ${SCOPE}`);
    expect(document.body.textContent).toContain("Unsaved changes");
    shown.value = false;
    await settle();
  });

  it("leaves the kept text where it is when it is taken down before it has loaded", async () => {
    dossierServer(() => new Promise(() => undefined));
    buffers.set(bufferKey(DRAFT, "scope.md"), { text: "Kept.\n", expect: "e".repeat(64) });
    const shown = ref(true);
    await mountWithApp({ setup: () => () => (shown.value ? h(DraftEditor, { draft: DRAFT, name: "scope.md" }) : null) });
    shown.value = false;
    await settle();
    await vi.dynamicImportSettled();
    await settle();
    expect(buffers.get(bufferKey(DRAFT, "scope.md"))?.text).toBe("Kept.\n");
    buffers.clear();
    const leaving = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(leaving);
    expect(leaving.defaultPrevented).toBe(false);
  });

  it("offers Discard only with unsaved changes, asks naming the file, keeps them on Cancel, and reloads the saved text on Discard", async () => {
    const fetcher = dossierServer(() => new Promise(() => undefined));
    buffers.set(bufferKey(DRAFT, "scope.md"), { text: "Kept.\n", expect: "e".repeat(64) });
    const dirty = vi.fn();
    const shown = ref(true);
    await mountWithApp({ setup: () => () => (shown.value ? h(DraftEditor, { draft: DRAFT, name: "scope.md", onDirty: dirty }) : null) });
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    expect(shownText()).toBe("Kept.\n");
    click("[data-discard]");
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-discard]")).not.toBeNull());
    expect(document.querySelector("[data-confirm-discard]")!.textContent).toContain("Discard your unsaved changes to scope.md?");
    click("[data-discard-cancel]");
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-discard]")).toBeNull());
    expect(shownText()).toBe("Kept.\n");
    expect(document.body.textContent).toContain("Unsaved changes");
    click("[data-discard]");
    await vi.waitFor(() => expect(document.querySelector("[data-discard-confirm]")).not.toBeNull());
    click("[data-discard-confirm]");
    await vi.waitFor(() => expect(shownText()).toBe(SCOPE));
    expect(document.body.textContent).toContain("Saved on disk");
    expect(document.querySelector("[data-discard]")).toBeNull();
    expect(dirty).toHaveBeenLastCalledWith(false);
    expect(fetcher.mock.calls.some(([path]) => path === "/api/draft/dossier/file")).toBe(false);
    shown.value = false;
    await settle();
    expect(buffers.has(bufferKey(DRAFT, "scope.md"))).toBe(false);
  });

  it("offers Discard once the text is edited here, and says a saved text that would not load", async () => {
    let reads = 0;
    dossierServer(() => new Promise(() => undefined), () => (reads++ ? Promise.reject(new TypeError("network")) : answer({ draft: DRAFT, name: "scope.md", text: SCOPE, expect: "e".repeat(64), editable: true })));
    await mountWithApp(DraftEditor, { draft: DRAFT, name: "scope.md" });
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    expect(document.querySelector("[data-discard]")).toBeNull();
    EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!.dispatch({ changes: { from: 0, insert: "Mine. " } });
    await settle();
    click("[data-discard]");
    await vi.waitFor(() => expect(document.querySelector("[data-discard-confirm]")).not.toBeNull());
    click("[data-discard-confirm]");
    await vi.waitFor(() => expect(document.querySelector('[role="alert"]')?.textContent).toBe("The server is not answering."));
    expect(shownText()).toBe(`Mine. ${SCOPE}`);
  });
});
