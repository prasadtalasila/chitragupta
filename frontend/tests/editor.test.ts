import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import * as client from "@/api/client";
import { createEditor } from "@/editor/codemirror";
import DraftEditor from "@/editor/DraftEditor.vue";
import { gateFindings, modeOf, styleFindings } from "@/editor/findings";
import { useAgentStore } from "@/stores/agent";
import { useConsoleStore } from "@/stores/console";
import { useDraftTitlesStore } from "@/stores/draftTitles";
import { useOutcomeStore } from "@/stores/outcome";

import { answer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";

const DRAFT = "content/drafts/dt-overview/survey.md";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;
const MOVED = "This draft changed on disk since you opened it, perhaps by the agent or in a terminal.";
const ENVELOPE = { command: "c", version: "1", notes: [] };
const GATE = { ...ENVELOPE, verb: "draft gate", problem: null, files: [{ path: DRAFT, ok: false, citations: 3, unknown: [{ line: 2, citekey: "sample_absent_2020", status: null }, { line: 3, citekey: "sample_unparsed_2021", status: "missing_pdf" }], outside: null, said: "1 of 3 citations is not a parsed paper in your corpus: sample_dt_sync_2023" }] };
const PASSING = { ...GATE, files: [{ path: DRAFT, ok: true, citations: 3, unknown: [], outside: null, said: "All 3 citations are in your corpus." }] };
const STYLE = {
  ...ENVELOPE,
  verb: "draft style",
  notice: "n",
  view: "live",
  warnings: [],
  drafts: [{ draft: DRAFT, language: "en-GB", language_source: "scope.md", proposed_language: null, vale_error: null, spelling_error: null, profile_warnings: [], lapsed: [], silenced: 0, findings: [
    { rule: "Vale.Spelling", match: "teh", line: 1, message: "Did you mean 'the'?", severity: "error", count: 1, dismissed: 0, id: "20c71a8", occurrences: [{ id: "20c71a8.db34", line: 1 }] },
    { rule: "house.Passive", match: "was done", line: 3, message: "Passive voice.", severity: "suggestion", count: 1, dismissed: 0, id: "b9ca401", occurrences: [{ id: "b9ca401.db34", line: 3 }] },
    { rule: "house.Long", match: "x", line: 2, message: "Long sentence.", severity: "warning", count: 1, dismissed: 0, id: "33c68b1", occurrences: [{ id: "33c68b1.db34", line: 2 }] },
  ] }],
};

function saved(fields: Record<string, unknown> = {}) {
  return { draft: DRAFT, expect: "f".repeat(64), snapshot: null, gate: GATE, agent_bound: false, ...fields };
}

describe("the editor's findings", () => {
  it("chooses the mode by suffix", () => {
    expect(modeOf("content/drafts/a/ch.tex")).toBe("latex");
    expect(modeOf(DRAFT)).toBe("markdown");
  });

  it("maps the gate's unknown keys and draft style's findings to their lines", () => {
    expect(gateFindings(saved() as never)).toEqual([
      { line: 2, message: "sample_absent_2020 is not a parsed paper in your corpus.", severity: "error", source: "citations" },
      { line: 3, message: "sample_unparsed_2021 is not a parsed paper in your corpus (missing_pdf).", severity: "error", source: "citations" },
    ]);
    expect(styleFindings(STYLE as never, "teh\nx\nwas done").map((found) => [found.line, found.severity, found.level, found.message])).toEqual([
      [1, "error", "error", "Did you mean 'the'?"],
      [3, "info", "suggestion", "Passive voice."],
      [2, "warning", "warning", "Long sentence."],
    ]);
  });
});

describe("CodeMirror", () => {
  afterEach(() => (document.body.innerHTML = ""));

  it("edits the text with the browser's spell checker, the page's nonce, and findings at their lines", () => {
    const parent = document.body.appendChild(document.createElement("div"));
    const changed = vi.fn();
    const editor = createEditor(parent, "# One\ntwo\nthree", "markdown", "n0nce", changed);
    const content = parent.querySelector(".cm-content") as HTMLElement;
    expect(content.getAttribute("spellcheck")).toBe("true");
    expect([...document.querySelectorAll("style")].some((found) => found.nonce === "n0nce" || found.getAttribute("nonce") === "n0nce")).toBe(true);
    editor.show([{ line: 9, message: "past the end", severity: "warning", source: "citations" }, { line: 0, message: "before", severity: "error", source: "citations" }]);
    editor.goto(2);
    expect(editor.text()).toBe("# One\ntwo\nthree");
    expect(changed).not.toHaveBeenCalled();
    editor.replace("# Other");
    expect(editor.text()).toBe("# Other");
    expect(changed).toHaveBeenCalledOnce();
    editor.destroy();
    const tex = createEditor(parent, "\\section{A}\ntwo", "latex", undefined, changed);
    expect(tex.text()).toBe("\\section{A}\ntwo");
    expect(tex.topLine()).toBe(1);
    tex.scrollToLine(9);
    expect(tex.scroller).toBe(parent.querySelector(".cm-scroller"));
    tex.destroy();
  });
});

function server(plan: { save?: () => Promise<unknown>; text?: () => Promise<unknown>; style?: () => Promise<unknown> } = {}) {
  const fetcher = vi.fn((path: string) => {
    if (path.startsWith("/api/draft/text?")) return plan.text ? plan.text() : answer({ draft: DRAFT, text: "# Twins\nteh\n", expect: "e".repeat(64) });
    if (path === "/api/draft/text") return plan.save ? plan.save() : answer(saved());
    if (path.startsWith("/api/draft/style")) return plan.style ? plan.style() : answer(STYLE);
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

async function opened(props: Record<string, unknown> = {}) {
  const mounted = await mountWithApp(DraftEditor, { draft: DRAFT, ...props });
  await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
  return mounted;
}

function click(selector: string): void {
  (document.querySelector(selector) as HTMLButtonElement).click();
}

function named(name: string): HTMLButtonElement {
  return [...document.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent?.trim() === name)!;
}

describe("the draft editor", () => {
  beforeEach(() => {
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
  });

  afterEach(unmountAll);

  it("saves the text with the expect it read, lists the gate's findings, and gives style's findings a card each", async () => {
    const fetcher = server();
    await opened();
    await vi.waitFor(() => expect(document.querySelectorAll("[data-style-card]")).toHaveLength(3));
    click("[data-editor-save]");
    await vi.waitFor(() => expect(useOutcomeStore().last[DRAFT]?.text).toBe(GATE.files[0]!.said));
    const [, init] = fetcher.mock.calls.find(([path]) => path === "/api/draft/text")! as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ draft: DRAFT, text: "# Twins\nteh\n", expect: "e".repeat(64) });
    await vi.waitFor(() => expect(document.querySelectorAll('[aria-label="Findings"] li')).toHaveLength(2));
    expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/style"))).toHaveLength(2);
    named("Line 2 · citations: sample_absent_2020 is not a parsed paper in your corpus.").click();
    expect(document.body.textContent).toContain("Saved on disk");
    const view = EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
    view.dispatch({ changes: { from: 0, insert: "x" } });
    await settle();
    expect(document.body.textContent).toContain("Unsaved changes");
  });

  it("says a passing gate, a snapshot, and offers to tell a bound agent", async () => {
    server({ save: () => answer(saved({ gate: PASSING, snapshot: "webapp-edit-x", agent_bound: true })), style: () => Promise.reject(new TypeError("network")) });
    await opened();
    click("[data-editor-save]");
    await vi.waitFor(() => expect(useOutcomeStore().last[DRAFT]?.text).toBe(PASSING.files[0]!.said));
    expect(document.body.textContent).toContain("A snapshot was taken first: webapp-edit-x.");
    await vi.waitFor(() => expect(document.body.textContent).toContain("draft style could not run"));
    named("Tell the agent").click();
    await vi.waitFor(() => expect(useAgentStore().draftText).toContain(`I edited ${DRAFT}`));
  });

  it("on a moved draft offers Compare, Discard mine and Keep mine, which replaces only after asking", async () => {
    let calls = 0;
    const fetcher = server({
      save: () => (calls++ ? answer(saved()) : answer({ refusal: { reason: "changed", message: MOVED, exit_code: 1 } }, 409)),
    });
    await opened();
    click("[data-editor-save]");
    await vi.waitFor(() => expect(document.querySelector("[data-moved]")).not.toBeNull());
    expect(document.querySelector('[role="alert"]')?.textContent).toBe(MOVED);
    named("Compare").click();
    await settle();
    expect(document.querySelector('[aria-label="On disk"]')?.textContent).toBe("# Twins\nteh\n");
    expect([...document.querySelectorAll("[data-moved-texts] figcaption")].map((found) => found.textContent)).toEqual(["Yours", "On disk"]);
    EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!.dispatch({ changes: { from: 0, insert: "Since. " } });
    await settle();
    expect(document.querySelector('[aria-label="Yours"]')?.textContent).toBe("Since. # Twins\nteh\n");
    named("Keep mine").click();
    await settle();
    named("Cancel").click();
    await settle();
    named("Keep mine").click();
    await settle();
    click("[data-replace]");
    await vi.waitFor(() => expect(document.querySelector("[data-moved]")).toBeNull());
    expect(fetcher.mock.calls.filter(([path]) => path === "/api/draft/text")).toHaveLength(2);
  });

  it("discards mine by loading the version on disk", async () => {
    server({ save: () => answer({ refusal: { reason: "changed", message: MOVED, exit_code: 1 } }, 409) });
    await opened();
    click("[data-editor-save]");
    await vi.waitFor(() => expect(document.querySelector("[data-moved]")).not.toBeNull());
    named("Discard mine").click();
    await vi.waitFor(() => expect(document.querySelector("[data-moved]")).toBeNull());
    expect(document.querySelector('[role="alert"]')).toBeNull();
    expect(document.body.textContent).toContain("Saved on disk");
  });

  it("offers no choice any more once the text on disk was taken in place of the edits", async () => {
    server({ save: () => answer({ refusal: { reason: "changed", message: MOVED, exit_code: 1 } }, 409) });
    const shown = ref<InstanceType<typeof DraftEditor> | null>(null);
    await opened({ ref: shown });
    click("[data-editor-save]");
    await vi.waitFor(() => expect(document.querySelector("[data-moved]")).not.toBeNull());
    await shown.value!.drop();
    await settle();
    expect(document.querySelector("[data-moved]")).toBeNull();
  });

  it("asks before discarding unsaved edits to a draft, naming the draft by its title", async () => {
    server();
    await opened();
    useDraftTitlesStore().remember([{ draft: DRAFT, title: "Digital twins: a survey" } as never]);
    EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!.dispatch({ changes: { from: 0, insert: "x" } });
    await settle();
    click("[data-discard]");
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-discard]")?.textContent).toContain("Discard your unsaved changes to Digital twins: a survey?"));
    click("[data-discard-confirm]");
    await vi.waitFor(() => expect(document.body.textContent).toContain("Saved on disk"));
    expect(EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!.state.doc.toString()).toBe("# Twins\nteh\n");
  });

  it("says a gate that could not run, and a moved draft it could not read again", async () => {
    let reads = 0;
    server({
      text: () => (reads++ ? Promise.reject(new TypeError("network")) : answer({ draft: DRAFT, text: "# T\n", expect: "e".repeat(64) })),
      save: () => answer(saved({ gate: { ...GATE, problem: "No ledger." } })),
    });
    await opened();
    click("[data-editor-save]");
    await vi.waitFor(() => expect(useOutcomeStore().last[DRAFT]?.text).toBe(`No ledger. ${GATE.files[0]!.said}`));
    unmountAll();
    reads = 0;
    server({
      text: () => (reads++ ? Promise.reject(new TypeError("network")) : answer({ draft: DRAFT, text: "# T\n", expect: "e".repeat(64) })),
      save: () => answer({ refusal: { reason: "changed", message: MOVED, exit_code: 1 } }, 409),
    });
    await opened();
    click("[data-editor-save]");
    await vi.waitFor(() => expect(document.querySelector('[role="alert"]')?.textContent).toBe(MOVED));
    expect(document.querySelector("[data-moved]")).toBeNull();
  });

  it("names the Save that failed, in the editor, the result line and the console", async () => {
    server({ save: () => answer({ detail: "boom" }, 500) });
    await opened();
    click("[data-editor-save]");
    const said = "The Save failed (500: boom).";
    await vi.waitFor(() => expect(document.querySelector('[role="alert"]')?.textContent).toBe(said));
    expect(useOutcomeStore().last[DRAFT]?.text).toBe(said);
    expect(useConsoleStore().last).toMatchObject({ title: "webapp: Save", text: said, failed: true });
    expect(document.querySelector("[data-moved]")).toBeNull();
  });

  it("says another refusal, and a draft that would not load", async () => {
    server({ save: () => answer({ refusal: { reason: "conflict", message: "The agent is writing this draft. Stop its turn or wait.", exit_code: 1 } }, 409) });
    await opened();
    click("[data-editor-save]");
    await vi.waitFor(() => expect(document.querySelector('[role="alert"]')?.textContent).toContain("The agent is writing this draft"));
    expect(document.querySelector("[data-moved]")).toBeNull();
    unmountAll();
    server({ text: () => Promise.reject(new TypeError("network")) });
    await mountWithApp(DraftEditor, { draft: DRAFT });
    await vi.waitFor(() => expect(document.querySelector('[role="alert"]')?.textContent).toBe("The server is not answering."));
    unmountAll();
    server({ save: () => Promise.reject(new TypeError("network")) });
    await opened();
    click("[data-editor-save]");
    await vi.waitFor(() => expect(document.querySelector('[role="alert"]')?.textContent).toBe("The server is not answering."));
  });
});
