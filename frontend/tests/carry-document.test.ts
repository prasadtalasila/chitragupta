import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import type { SectionEntry } from "@/api/generated/draft/dossier/sections";
import { HELD, WRITING } from "@/carry/labels";
import { NOTHING } from "@/carry/useCarry";
import { bufferKey, buffers } from "@/editor/buffers";
import { useAgentStore } from "@/stores/agent";
import { useCarryStore } from "@/stores/carry";
import { useLayoutStore } from "@/stores/layout";
import DraftDocument from "@/workspace/DraftDocument.vue";
import type { Mode } from "@/workspace/modes";

import { SESSION, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { carried, plan, respond, SURVEY, targets, undone } from "./carry-data";
import { answer, ledgerAnswer } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { GATE } from "./steps-data";

const TEXT = "# Twins\n\n## One\n\nPara one.\n\n## Two\n\nPara two.\n";
const OTHER = "content/drafts/dt-overview/other.md";
const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

let texts: string[];
let disk = "";

function section(title: string, level: number, start: number, end: number): SectionEntry {
  return { title, level, start, end, lines: end - start + 1 };
}

const SECTIONS_OF: Record<string, SectionEntry[]> = {
  [TEXT]: [section("Twins", 1, 1, 2), section("One", 2, 3, 6), section("Two", 2, 7, 9)],
  [`${TEXT}\nAfter undo.\n`]: [section("Twins", 1, 1, 2), section("One", 2, 3, 6), section("Two", 2, 7, 11)],
  ["Plain.\n\n## Late\n"]: [section("Late", 2, 3, 3)],
};

function sectionsOf(text: string) {
  return answer({ verb: "draft dossier sections", command: "c", version: "1", draft: SURVEY, citekeys: false, sections: SECTIONS_OF[text]!, table: null, written: null, unattributed: [], recorded: [], notes: [] });
}

function told(text: string) {
  disk = text;
  return answer({ draft: SURVEY, text, expect: "e".repeat(64) });
}

function serve() {
  const fetcher = vi.fn((path: string) => {
    if (path.startsWith("/api/corpus/")) return answer(ledgerAnswer(path));
    if (path.startsWith("/api/draft/text?") && texts[0] === "hold") return texts.length > 1 ? told(texts.splice(1, 1)[0]!) : new Promise(() => undefined);
    if (path.startsWith("/api/draft/text?")) return told((texts.length > 1 ? texts.shift() : texts[0])!);
    if (path.startsWith("/api/draft/dossier/sections?")) return sectionsOf(disk);
    if (path === "/api/draft/text") return answer({ draft: SURVEY, expect: "f".repeat(64), snapshot: null, gate: GATE, agent_bound: false });
    if (path.startsWith("/api/draft/style")) return answer({ command: "c", version: "1", notes: [], verb: "draft style", notice: "n", view: "live", warnings: [], drafts: [] });
    if (path === "/api/draft/actions/list") return answer({ command: "c", version: "1", notes: [], verb: "draft actions list", actions: [] });
    if (path.startsWith("/api/draft/dossier/file?")) return answer({ draft: SURVEY, name: "scope.md", text: "# Scope\n\n## Reader\n", expect: "e".repeat(64), editable: true });
    if (path.startsWith("/api/draft/carry/targets")) return respond({ body: targets() });
    if (path.startsWith("/api/draft/carry/plan")) return respond({ body: plan({ target: OTHER }) });
    if (path.startsWith("/api/draft/carry/apply")) return respond({ body: carried({ target: OTHER }) });
    if (path.startsWith("/api/draft/carry/undo")) return respond({ body: undone({ target: SURVEY }) });
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  withToken();
  observer = stubResizeObserver();
  texts = [TEXT];
  buffers.clear();
});
afterEach(() => {
  document.getSelection()!.removeAllRanges();
  unmountAll();
});

async function opened(start: Mode, props: Record<string, unknown> = {}, before: () => void = () => undefined) {
  serve();
  const mode = ref<Mode>(start);
  const slot = ref<{ carry: (() => void) | null; carryBlocked: string | null }>({ carry: null, carryBlocked: null });
  const mounted = await mountWithApp(
    {
      setup: () => {
        before();
        return () => h(DraftDocument, { draft: SURVEY, mode: mode.value, ...props, onMode: (next: Mode) => (mode.value = next) }, { toolbar: (found: { carry: (() => void) | null; carryBlocked: string | null }) => ((slot.value = found), h("p")) });
      },
    },
    {},
    "/drafts/dt-overview/survey",
  );
  useLayoutStore().setScreen("draft");
  useLayoutStore().setWidth(1440);
  observer.resize(document.querySelector("[data-document]")!.parentElement!, 1200);
  await settle();
  await vi.waitFor(() => expect(document.querySelector(start === "read" ? "[data-read] h2" : ".cm-content")).not.toBeNull());
  return { ...mounted, mode, slot };
}

function read(): HTMLElement {
  return document.querySelector<HTMLElement>("[data-read]")!;
}

function view(): EditorView {
  return EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
}

async function described(): Promise<string> {
  await vi.waitFor(() => expect(document.querySelector("[data-carry-dialog] [data-target-row]")).not.toBeNull());
  return document.querySelector("[data-carry-dialog]")!.textContent!;
}

describe("starting a carry from the draft", () => {
  it("carries the Read pane's focused block, or its section when the block is a heading", async () => {
    const { slot } = await opened("read");
    expect(slot.value.carryBlocked).toBeNull();
    const blocks = read().querySelectorAll<HTMLElement>(":scope > [data-line]");
    blocks.forEach((block) => (block.tabIndex = block.dataset.line === "5" ? 0 : -1));
    slot.value.carry!();
    expect(await described()).toContain("From survey.md: lines 5–5.");
    document.querySelector<HTMLButtonElement>("[data-carry-dialog] [data-carry-next]")!.click();
    await settle();
    blocks.forEach((block) => (block.tabIndex = block.dataset.line === "7" ? 0 : -1));
    slot.value.carry!();
    await settle();
    expect(await described()).toContain("From survey.md: the section “Two”.");
  });

  it("carries the blocks a Read selection touches, and says what to do when nothing is chosen", async () => {
    const { slot } = await opened("read");
    const paragraphs = read().querySelectorAll("p");
    document.getSelection()!.setBaseAndExtent(paragraphs[0]!.firstChild!, 2, paragraphs[1]!.firstChild!, 2);
    slot.value.carry!();
    expect(await described()).toContain("From survey.md: lines 5–9.");
    document.getSelection()!.removeAllRanges();
    read().querySelectorAll<HTMLElement>(":scope > [data-line]").forEach((block) => (block.tabIndex = -1));
    slot.value.carry!();
    await settle();
    expect(document.querySelector('[data-carry-note]')!.textContent).toBe(NOTHING);
  });

  it("carries the editor's selection, else the section holding its cursor, and shows the bar for a selection", async () => {
    const { slot } = await opened("edit");
    const editor = view();
    editor.dispatch({ selection: { anchor: editor.state.doc.line(5).from + 2, head: editor.state.doc.line(9).from } });
    await settle();
    expect(document.querySelector("[data-selection-count]")!.textContent).toBe("2 blocks selected");
    slot.value.carry!();
    expect(await described()).toContain("From survey.md: lines 5–8.");
    editor.dispatch({ selection: { anchor: editor.state.doc.line(9).from } });
    await settle();
    expect(document.querySelector("[data-selection-bar]")).toBeNull();
    slot.value.carry!();
    await settle();
    expect(await described()).toContain("From survey.md: the section “Two”.");
    document.querySelector<HTMLButtonElement>("[data-selection-bar] [data-carry-copy]")?.click();
  });

  it("says what to do in Edit with the cursor above every heading", async () => {
    texts = ["Plain.\n\n## Late\n"];
    const { slot } = await opened("edit");
    slot.value.carry!();
    await settle();
    expect(document.querySelector('[data-carry-note]')!.textContent).toBe(NOTHING);
  });

  it("says what to do when the editor has not loaded its text yet", async () => {
    texts = ["hold", TEXT];
    serve();
    const slot = ref<{ carry: (() => void) | null }>({ carry: null });
    await mountWithApp({ setup: () => () => h(DraftDocument, { draft: SURVEY, mode: "edit" }, { toolbar: (found: { carry: (() => void) | null }) => ((slot.value = found), h("p")) }) }, {}, "/drafts/dt-overview/survey");
    await vi.waitFor(() => expect(slot.value.carry).not.toBeNull());
    await vi.waitFor(() => expect(document.querySelector("[data-editor]")).not.toBeNull());
    slot.value.carry!();
    await settle();
    expect(document.querySelector('[data-carry-note]')!.textContent).toBe(NOTHING);
  });

  it("does nothing from the bar once the Read selection it showed for has gone", async () => {
    await opened("read");
    const paragraphs = read().querySelectorAll("p");
    document.getSelection()!.setBaseAndExtent(paragraphs[0]!.firstChild!, 2, paragraphs[1]!.firstChild!, 2);
    document.dispatchEvent(new Event("selectionchange"));
    await settle();
    document.getSelection()!.removeAllRanges();
    document.querySelector<HTMLButtonElement>("[data-selection-bar] [data-carry-copy]")!.click();
    await settle();
    expect(document.querySelector("[data-carry-dialog]")).toBeNull();
  });

  it("carries a selection from the bar over the editor, taking its lines on the click", async () => {
    await opened("edit");
    const editor = view();
    editor.dispatch({ selection: { anchor: editor.state.doc.line(3).from, head: editor.state.doc.line(5).to } });
    await settle();
    document.querySelector<HTMLButtonElement>("[data-selection-bar] [data-carry-move]")!.click();
    expect(await described()).toContain("From survey.md: lines 3–5.");
    expect(document.querySelector<HTMLInputElement>('[data-carry-dialog] [data-kind="move"]')!.checked).toBe(true);
  });

  it("blocks every entry until both drafts are saved, and Move while the agent writes this draft", async () => {
    const { slot } = await opened("edit");
    view().dispatch({ changes: { from: 0, insert: "x" } });
    await settle();
    expect(slot.value.carryBlocked).toBe("Save first: the editor has unsaved changes.");
    unmountAll();
    buffers.set(bufferKey(SURVEY), { text: "y", expect: "e" });
    const again = await opened("read");
    expect(again.slot.value.carryBlocked).toBe("Save first: the editor has unsaved changes.");
    buffers.clear();
    useAgentStore().$patch({ session: { ...SESSION, binding: { draft: SURVEY, new: false, snapshot: "s", gate: "unchecked" } } });
    await settle();
    again.slot.value.carry!();
    await described();
    expect(document.querySelector<HTMLInputElement>('[data-carry-dialog] [data-kind="move"]')!.disabled).toBe(true);
    expect(document.querySelector("#carry-move-blocked")!.textContent).toBe(`Move: ${HELD}`);
    useAgentStore().$patch({ running: true });
    await settle();
    expect(document.querySelector("#carry-move-blocked")!.textContent).toBe(`Move: ${WRITING}`);
  });

  it("offers a section's carry from beside its heading, and a dossier file none", async () => {
    await opened("read");
    read().querySelectorAll("h2")[1]!.dispatchEvent(new Event("mouseover", { bubbles: true }));
    await settle();
    document.querySelector<HTMLButtonElement>("[data-heading-carry] button")!.click();
    await settle();
    document.querySelector<HTMLButtonElement>("[data-heading-menu] [data-carry-copy]")!.click();
    expect(await described()).toContain("the section “Two”");
    unmountAll();
    const dossier = await opened("read", { name: "scope.md" });
    expect([dossier.slot.value.carry, document.querySelector("[data-selection-bar]")]).toEqual([null, null]);
  });
});

describe("the carry's result on its target", () => {
  it("opens the target after a carry, on the carried section, with the banner and the chip until the next save", async () => {
    const { slot, router } = await opened("read");
    slot.value.carry!();
    await described();
    document.querySelector<HTMLButtonElement>("[data-carry-dialog] [data-carry-next]")!.click();
    await vi.waitFor(() => expect(document.querySelector("[data-carry-apply]")).not.toBeNull());
    document.querySelector<HTMLButtonElement>("[data-carry-apply]")!.click();
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe("/drafts/dt-overview/other"));
    expect(router.currentRoute.value.query.step).toBe("content");
    expect(useCarryStore().result?.target).toBe(OTHER);
  });

  it("shows the banner and the chip on the carry's target, clears the chip on a save, and reads the text again after Undo", async () => {
    texts = [TEXT, `${TEXT}\nAfter undo.\n`, TEXT];
    const scrolled = vi.spyOn(HTMLElement.prototype, "offsetTop", "get").mockReturnValue(0);
    const { mode, router } = await opened("read", {}, () => useCarryStore().carried(carried({ target: SURVEY, position: { kind: "before", heading: "Two", line: 6 } })));
    expect(document.querySelector("[data-carry-banner]")).not.toBeNull();
    await vi.waitFor(() => expect(document.querySelector("[data-carried-chip]")).not.toBeNull());
    expect(scrolled).toHaveBeenCalled();
    document.querySelector<HTMLButtonElement>("[data-carry-changes]")!.click();
    await settle();
    expect(router.currentRoute.value.query.step).toBe("carries");
    document.querySelector<HTMLButtonElement>("[data-carry-undo]")!.click();
    await vi.waitFor(() => expect(read().textContent).toContain("After undo."));
    expect(document.querySelector("[data-carry-banner]")).toBeNull();
    useCarryStore().carried(carried({ target: SURVEY }));
    mode.value = "edit";
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    view().dispatch({ changes: { from: 0, insert: "z" } });
    document.querySelector<HTMLButtonElement>("[data-editor-save]")!.click();
    await vi.waitFor(() => expect(useCarryStore().chips[SURVEY]).toBeUndefined());
  });
});
