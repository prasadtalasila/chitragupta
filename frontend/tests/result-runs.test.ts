import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import DraftEditor from "@/editor/DraftEditor.vue";
import { useAgentStore } from "@/stores/agent";
import { useConfirmStore } from "@/stores/confirm";
import { useConsoleStore } from "@/stores/console";
import { CONSOLE_OPEN_KEY, useLayoutStore } from "@/stores/layout";
import { useOutcomeStore } from "@/stores/outcome";
import DraftToolbar from "@/workspace/DraftToolbar.vue";

import { SESSION, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { answer, SYNC } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { CONFIRMED, DRAFT, GATE } from "./steps-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

const ON_DISK = "e".repeat(64);
const SAVED = "f".repeat(64);
const PASSED = "All 4 citations are in your corpus.";
const MISSING = `1 of 4 citations is not a parsed paper in your corpus: ${SYNC}`;
const FAILING = { ...GATE, files: [{ path: DRAFT, ok: false, citations: 4, unknown: [{ line: 5, citekey: SYNC, status: null }], outside: null, said: MISSING }] };
const EMPTY = "ledger is empty -- run `chitragupta corpus sync` first.";
const MOVED = { refusal: { reason: "conflict", message: "This draft changed on disk since you opened it.", exit_code: 1 } };
const STAMPED = "Stamped. The agent's next revision starts from this text and corpus.";

let plan: Record<string, () => Promise<unknown>>;

beforeEach(() => {
  localStorage.clear();
  stubResizeObserver();
  withToken();
  plan = {};
  vi.stubGlobal("fetch", vi.fn((path: string) => {
    const at = path.split("?")[0]!;
    if (plan[at]) return plan[at]();
    if (at === "/api/draft/gate") return answer(GATE);
    if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text: "# T\n", expect: ON_DISK });
    if (at === "/api/draft/text") return answer({ draft: DRAFT, expect: SAVED, snapshot: null, gate: GATE, agent_bound: false });
    return new Promise(() => undefined);
  }));
});
afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

const outcome = () => useOutcomeStore().last[DRAFT];
const log = () => useConsoleStore();

async function toolbar(): Promise<void> {
  await mountWithApp(DraftToolbar, { draft: DRAFT, mode: "read", fits: true, entry: null, expect: ON_DISK });
  useAgentStore().$patch({ session: { ...SESSION, binding: null } });
  useLayoutStore().setScreen("draft");
  await settle();
}

async function press(selector: string): Promise<void> {
  document.querySelector<HTMLElement>(selector)!.click();
  await settle();
  await settle();
}

async function editor(): Promise<void> {
  await mountWithApp(DraftEditor, { draft: DRAFT });
  await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
}

function quiet(): void {
  expect(useLayoutStore().consoleShown).toBe(false);
  expect(localStorage.getItem(CONSOLE_OPEN_KEY)).toBeNull();
}

describe("Check citations on the result line", () => {
  it("says the core's sentence and leaves the console folded, marked and holding the run", async () => {
    await toolbar();
    await press("[data-gate]");
    expect(outcome()).toMatchObject({ state: "ok", text: PASSED, expect: ON_DISK, unknown: [], entry: log().last!.id });
    expect(log().entries).toHaveLength(1);
    expect(log().unread).toBe(true);
    quiet();
  });

  it("says what is missing, with where it is cited", async () => {
    plan["/api/draft/gate"] = () => answer(FAILING);
    await toolbar();
    await press("[data-gate]");
    expect(outcome()).toMatchObject({ state: "failed", text: MISSING, unknown: [{ line: 5, citekey: SYNC }] });
  });

  it("says first why no citekey can be checked, and is never green then", async () => {
    plan["/api/draft/gate"] = () => answer({ ...GATE, problem: EMPTY });
    await toolbar();
    await press("[data-gate]");
    expect(outcome()).toMatchObject({ state: "failed", text: `${EMPTY} ${PASSED}` });
  });

  it.each([true, false])("says a refusal with the console open: %s", async (open) => {
    plan["/api/draft/gate"] = () => answer({ detail: "boom" }, 500);
    await toolbar();
    useLayoutStore().setConsoleOpen(open);
    await press("[data-gate]");
    expect(outcome()).toMatchObject({ state: "refused", entry: log().last!.id });
    expect(outcome()!.text).toContain("500: boom");
    expect(log().last!.failed).toBe(true);
    expect(useLayoutStore().consoleShown).toBe(open);
  });

  it("says a server that does not answer", async () => {
    plan["/api/draft/gate"] = () => Promise.reject(new TypeError("network"));
    await toolbar();
    await press("[data-gate]");
    expect(outcome()).toMatchObject({ state: "refused", text: "The server is not answering." });
  });
});

describe("Stamp on the result line", () => {
  async function asked(): Promise<void> {
    plan["/api/confirm"] = () => answer(CONFIRMED);
    await toolbar();
    await press("[data-stamp]");
    await vi.waitFor(() => expect(useConfirmStore().confirmation).not.toBeNull());
  }

  it("says the core's sentence, quietly", async () => {
    await asked();
    plan["/api/draft/dossier/stamp"] = () => answer({ payload: { command: "c", version: "1", notes: [], verb: "draft dossier stamp", draft: DRAFT, digest: "d", stage: "draft", results_left: [], said: STAMPED }, snapshot: null, gate: null });
    await useConfirmStore().go();
    await vi.waitFor(() => expect(outcome()).toMatchObject({ state: "ok", text: STAMPED, entry: log().last!.id }));
    quiet();
  });

  it("says nothing when it is cancelled", async () => {
    await asked();
    useConfirmStore().cancel();
    await settle();
    expect(outcome()).toBeUndefined();
    expect(log().entries).toEqual([]);
  });

  it("says a refusal, quietly", async () => {
    await asked();
    plan["/api/draft/dossier/stamp"] = () => answer(MOVED, 409);
    await useConfirmStore().go();
    await vi.waitFor(() => expect(outcome()).toMatchObject({ state: "refused", text: MOVED.refusal.message, entry: log().last!.id }));
    quiet();
  });
});

describe("Save on the result line", () => {
  it("says the check it ran, about the text it saved, and logs that check quietly", async () => {
    await editor();
    await press("[data-editor-save]");
    await vi.waitFor(() => expect(outcome()).toMatchObject({ state: "ok", text: PASSED, expect: SAVED, entry: log().last!.id }));
    expect(log().entries).toHaveLength(1);
    expect(document.body.textContent).not.toContain(PASSED);
    quiet();
  });

  it("says a refusal, which the editor keeps beside its choice too", async () => {
    await editor();
    plan["/api/draft/text"] = () => answer(MOVED, 409);
    await press("[data-editor-save]");
    await vi.waitFor(() => expect(outcome()).toMatchObject({ state: "refused", text: MOVED.refusal.message }));
    expect(document.querySelector('[role="alert"]')!.textContent).toBe(MOVED.refusal.message);
    expect(log().last).toMatchObject({ failed: true });
    quiet();
  });
});
