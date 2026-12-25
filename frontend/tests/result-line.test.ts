import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import { useConsoleStore } from "@/stores/console";
import { useLayoutStore } from "@/stores/layout";
import { type Outcome, useOutcomeStore } from "@/stores/outcome";
import { useStepsStore } from "@/stores/steps";
import DraftDocument from "@/workspace/DraftDocument.vue";
import ResultLine from "@/workspace/ResultLine.vue";

import { withToken } from "./agent-server";
import { answer, SYNC } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { DRAFT, stepsEntry } from "./steps-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;
const PASSED = "All 4 citations are in your corpus.";
const FAILED = `1 of 4 citations is not a parsed paper in your corpus: ${SYNC}`;
const UNKNOWN = [{ line: 5, citekey: SYNC }];
const GATE = { path: DRAFT, ok: false, citations: 4, unknown: [{ ...UNKNOWN[0]!, status: null }], outside: null, said: FAILED };
const TIME = Date.UTC(2026, 11, 25, 12, 0, 0);
const OTHER = "content/drafts/dt-overview/other.md";

function outcome(fields: Partial<Outcome> = {}): Outcome {
  return { state: "ok", text: PASSED, expect: "a", time: TIME, entry: 1, unknown: [], ...fields };
}

const line = () => document.querySelector<HTMLElement>("[data-result-line]")!;
const status = () => line().querySelector<HTMLElement>('[role="status"]')!;
const buttons = () => [...line().querySelectorAll("button")].map((found) => found.textContent!.trim());

beforeEach(() => {
  stubResizeObserver();
  withToken();
});
afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

describe("the result line", () => {
  async function drawn(props: Record<string, unknown>, width = 1440) {
    const show = vi.fn();
    const command = vi.fn();
    await mountWithApp(ResultLine, { outcome: null, gate: null, onShow: show, onCommand: command, ...props });
    useLayoutStore().setScreen("draft");
    useLayoutStore().setWidth(width);
    await settle();
    return { show, command };
  }

  it("says a run that went well, its time, and offers its command", async () => {
    const { command } = await drawn({ outcome: outcome() });
    expect(status().textContent).toContain(`Done: ${PASSED}`);
    expect(status().querySelector("time")!.textContent).toBe(new Date(TIME).toLocaleTimeString());
    expect(buttons()).toEqual(["Command"]);
    line().querySelector("button")!.click();
    expect(command).toHaveBeenCalledOnce();
  });

  it("says a failed check and offers its missing citations", async () => {
    const { show } = await drawn({ outcome: outcome({ state: "failed", text: FAILED, unknown: UNKNOWN }) });
    expect(status().textContent).toContain(`Failed: ${FAILED}`);
    expect(buttons()).toEqual(["Show it", "Command"]);
    line().querySelector("button")!.click();
    expect(show).toHaveBeenCalledOnce();
  });

  it("says a refusal in the server's words", async () => {
    await drawn({ outcome: outcome({ state: "refused", text: "The draft changed on disk." }) });
    expect(status().textContent).toContain("Refused: The draft changed on disk.");
    expect(buttons()).toEqual(["Command"]);
  });

  it("offers no command for a run the console does not hold", async () => {
    await drawn({ outcome: outcome({ entry: null }) });
    expect(buttons()).toEqual([]);
  });

  it("says what is missing when nothing has run, with no time and no command", async () => {
    await drawn({ gate: GATE });
    expect(status().textContent).toContain(FAILED);
    expect(status().querySelector("time")).toBeNull();
    expect(buttons()).toEqual(["Show it"]);
  });

  it("says nothing when all is well and nothing has run, and keeps its live region", async () => {
    await drawn({ gate: { ...GATE, ok: true, unknown: [], said: PASSED } });
    expect(status().textContent).toBe("");
    expect(line().classList).toContain("sr-only");
    expect(buttons()).toEqual([]);
  });

  it("keeps to one row on a phone, with the sentence and Show it", async () => {
    await drawn({ outcome: outcome({ state: "failed", text: FAILED, unknown: UNKNOWN }) }, 390);
    expect(buttons()).toEqual(["Show it"]);
    expect(status().classList).toContain("truncate");
    expect(status().querySelector("time")!.classList).toContain("sr-only");
  });
});

describe("the result line under the draft's toolbar", () => {
  let expectNow = "e".repeat(64);
  let text = "# T\n";
  beforeEach(() => {
    text = "# T\n";
  });

  async function documentOf(props: Record<string, unknown> = {}, gate: typeof GATE | null = null) {
    expectNow = "e".repeat(64);
    vi.stubGlobal("fetch", vi.fn((path: string) => {
      if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text, expect: expectNow });
      if (path.startsWith("/api/draft/dossier/file?")) return answer({ draft: DRAFT, name: "scope.md", text: "# T\n", expect: expectNow, editable: true });
      return new Promise(() => undefined);
    }));
    const draft = ref(DRAFT);
    const shown = ref<{ reload(): Promise<void> } | null>(null);
    await mountWithApp({ setup: () => () => h(DraftDocument, { ref: shown, draft: draft.value, mode: "read", ...props }) });
    useStepsStore().drafts[DRAFT] = { state: "ready", entry: stepsEntry({ gate }), problem: null };
    await vi.waitFor(() => expect(document.querySelector("[data-read-side] h1")).not.toBeNull());
    return { draft, shown };
  }

  function say(draft: string, text: string): void {
    useOutcomeStore().say(draft, { state: "ok", text, expect: "e".repeat(64), entry: null, unknown: [] });
  }

  it("replaces one run's result with the next", async () => {
    await documentOf();
    say(DRAFT, "First.");
    await settle();
    say(DRAFT, "Second.");
    await settle();
    expect(status().textContent).toContain("Second.");
    expect(status().textContent).not.toContain("First.");
  });

  it("drops a result once the draft on disk is another text", async () => {
    const { shown } = await documentOf();
    say(DRAFT, "First.");
    await settle();
    expect(status().textContent).toContain("First.");
    expectNow = "f".repeat(64);
    await shown.value!.reload();
    await settle();
    expect(status().textContent).toBe("");
  });

  it("never shows another draft's result", async () => {
    await documentOf();
    say(OTHER, "Theirs.");
    await settle();
    expect(status().textContent).toBe("");
  });

  it("says missing citations as the draft opens", async () => {
    await documentOf({}, GATE);
    expect(status().textContent).toContain(FAILED);
  });

  it("says a run's result over a dossier file too, with no place in it to go to, and nothing unasked", async () => {
    await documentOf({ name: "scope.md" }, GATE);
    expect(status().textContent).toBe("");
    useOutcomeStore().say(DRAFT, { state: "failed", text: FAILED, expect: "e".repeat(64), entry: 1, unknown: UNKNOWN });
    await settle();
    expect(status().textContent).toContain(FAILED);
    expect(buttons()).toEqual(["Command"]);
  });

  const LINES = "# T\n\nOne.\n\nTwo.\n\nThree.\n";
  const THREE = [{ line: 3, citekey: "sample_a_2020" }, { line: 5, citekey: SYNC }, { line: 7, citekey: "sample_c_2022" }];

  function missing(unknown: Outcome["unknown"]): void {
    useOutcomeStore().say(DRAFT, { state: "failed", text: FAILED, expect: "e".repeat(64), entry: null, unknown });
  }

  async function showIt(): Promise<void> {
    line().querySelector<HTMLElement>("[data-show-unknown]")!.click();
    await settle();
  }

  const aimed = () => document.querySelector("[data-read-side] [data-target]")?.textContent;

  it("goes to each missing citation in turn in Read, then to the first again, and starts over for a new result", async () => {
    text = LINES;
    await documentOf();
    missing(THREE);
    await settle();
    const seen: (string | null | undefined)[] = [];
    for (let press = 0; press < 5; press++) {
      await showIt();
      seen.push(aimed());
    }
    expect(seen).toEqual(["One.", "Two.", "Three.", "One.", "Two."]);
    expect(document.activeElement?.textContent).toBe("Two.");
    missing(THREE.slice(1));
    await settle();
    await showIt();
    expect(aimed()).toBe("Two.");
  });

  it("moves the cursor in Edit without leaving it, and stops at the last line of a shorter text", async () => {
    text = LINES;
    const mode = vi.fn();
    await documentOf({ mode: "edit", onMode: mode });
    await vi.waitFor(() => expect(document.querySelector("[data-edit-side] .cm-content")).not.toBeNull());
    const view = EditorView.findFromDOM(document.querySelector("[data-edit-side] .cm-editor") as HTMLElement)!;
    const at = () => view.state.doc.lineAt(view.state.selection.main.head).number;
    missing([THREE[1]!, { line: 99, citekey: SYNC }]);
    await settle();
    await showIt();
    expect(at()).toBe(5);
    await showIt();
    expect(at()).toBe(view.state.doc.lines);
    expect(mode).not.toHaveBeenCalled();
  });

  it("does nothing while the text is still loading", async () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
    await mountWithApp(DraftDocument, { draft: DRAFT, mode: "read" });
    useStepsStore().drafts[DRAFT] = { state: "ready", entry: stepsEntry({ gate: GATE }), problem: null };
    await settle();
    await showIt();
    expect(aimed()).toBeUndefined();
  });

  it("opens the console at the run's entry on Command", async () => {
    await documentOf();
    const log = useConsoleStore();
    const entry = log.webapp("Save");
    useLayoutStore().setConsoleOpen(false);
    useOutcomeStore().say(DRAFT, { state: "ok", text: PASSED, expect: "e".repeat(64), entry, unknown: [] });
    await settle();
    line().querySelector<HTMLElement>("[data-result-command]")!.click();
    await settle();
    expect(useLayoutStore().consoleShown).toBe(true);
    expect(log.revealed).toBe(entry);
  });
});
