import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import { bufferKey, buffers } from "@/editor/buffers";
import DraftEditor from "@/editor/DraftEditor.vue";
import { useOutcomeStore } from "@/stores/outcome";

import { answer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";

const DRAFT = "content/drafts/dt-overview/survey.md";
const ENVELOPE = { command: "c", version: "1", notes: [] };
const GATE = { ...ENVELOPE, verb: "draft gate", problem: null, files: [{ path: DRAFT, ok: false, citations: 1, unknown: [{ line: 2, citekey: "sample_absent_2020", status: null }], outside: null, said: "1 of 1 citations is not a parsed paper in your corpus: sample_dt_sync_2023" }] };

function saved() {
  return { draft: DRAFT, expect: "f".repeat(64), snapshot: null, gate: GATE, agent_bound: false };
}

function server(plan: { save?: () => Promise<unknown>; read?: () => Promise<unknown> } = {}) {
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      if (path.startsWith("/api/draft/text?") && plan.read) return plan.read();
      if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text: "# Twins\nteh\n", expect: "e".repeat(64) });
      if (path === "/api/draft/text") return plan.save ? plan.save() : answer(saved());
      return new Promise(() => undefined);
    }),
  );
}

async function opened() {
  await mountWithApp(DraftEditor, { draft: DRAFT });
  await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
}

function view(): EditorView {
  return EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
}

function click(selector: string): void {
  (document.querySelector(selector) as HTMLButtonElement).click();
}

describe("unsaved text when the editor closes or the page unloads", () => {
  beforeEach(() => {
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
  });

  afterEach(() => {
    unmountAll();
    buffers.clear();
  });

  it("forgets a buffer whose text a save that answered after the editor closed put on disk, and keeps the new fingerprint for one it did not", async () => {
    const answers: (() => void)[] = [];
    server({ save: () => new Promise((done) => answers.push(() => done(answer(saved())))) });
    await opened();
    view().dispatch({ changes: { from: 0, insert: "x" } });
    click("[data-editor-save]");
    await vi.waitFor(() => expect(answers).toHaveLength(1));
    unmountAll();
    expect(buffers.get(bufferKey(DRAFT))?.expect).toBe("e".repeat(64));
    answers[0]!();
    await vi.waitFor(() => expect(buffers.has(bufferKey(DRAFT))).toBe(false));
    await opened();
    view().dispatch({ changes: { from: 0, insert: "y" } });
    click("[data-editor-save]");
    await vi.waitFor(() => expect(answers).toHaveLength(2));
    view().dispatch({ changes: { from: 0, insert: "z" } });
    unmountAll();
    answers[1]!();
    await vi.waitFor(() => expect(buffers.get(bufferKey(DRAFT))?.expect).toBe("f".repeat(64)));
    expect(buffers.get(bufferKey(DRAFT))?.text).toBe("zy# Twins\nteh\n");
    buffers.clear();
  });

  it("keeps no text the person discarded, though they leave before the file is read again", async () => {
    const plan: Parameters<typeof server>[0] = {};
    server(plan);
    await opened();
    view().dispatch({ changes: { from: 0, insert: "x" } });
    let fail = () => undefined as void;
    plan.read = () => new Promise((_, no) => (fail = () => no(new TypeError("gone"))));
    const discard = async () => {
      await nextTick();
      click("[data-discard]");
      await nextTick();
      click("[data-discard-confirm]");
      await nextTick();
    };
    await discard();
    fail();
    await vi.waitFor(() => expect(document.querySelector("[data-discard]")).not.toBeNull());
    expect(document.body.textContent).toContain("Unsaved changes");
    await discard();
    unmountAll();
    fail();
    await nextTick();
    expect(buffers.has(bufferKey(DRAFT))).toBe(false);
    const event = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(event);
    expect(event.defaultPrevented).toBe(false);
  });

  it("asks before the page unloads only while text is unsaved, in the editor or kept from one taken down", async () => {
    const leaving = () => {
      const event = new Event("beforeunload", { cancelable: true });
      window.dispatchEvent(event);
      return event.defaultPrevented;
    };
    const added = vi.spyOn(window, "addEventListener");
    server();
    await opened();
    expect(leaving()).toBe(false);
    expect(added.mock.calls.filter(([type]) => type === "beforeunload")).toEqual([]);
    view().dispatch({ changes: { from: 0, insert: "x" } });
    expect(leaving()).toBe(true);
    click("[data-editor-save]");
    await vi.waitFor(() => expect(useOutcomeStore().last[DRAFT]?.state).toBe("failed"));
    expect(leaving()).toBe(false);
    view().dispatch({ changes: { from: 0, insert: "y" } });
    unmountAll();
    expect(leaving()).toBe(true);
    buffers.delete(bufferKey(DRAFT));
    expect(leaving()).toBe(false);
  });
});
