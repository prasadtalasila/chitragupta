import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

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

  async function documentOf(props: Record<string, unknown> = {}, gate: typeof GATE | null = null) {
    expectNow = "e".repeat(64);
    vi.stubGlobal("fetch", vi.fn((path: string) => {
      if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text: "# T\n", expect: expectNow });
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

  it("is not drawn over a dossier file", async () => {
    await documentOf({ name: "scope.md" }, GATE);
    expect(document.querySelector("[data-result-line]")).toBeNull();
  });
});
