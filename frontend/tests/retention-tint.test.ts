import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { applyTint, clearTint, tintOf } from "@/document/tint";
import { useAgentStore } from "@/stores/agent";
import DraftToolbar from "@/workspace/DraftToolbar.vue";

import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";
import { stepsAt } from "./steps-dom";

function block(line: number, html: string): string {
  return `<p data-line="${line}">${html}</p>`;
}

function marks(root: ParentNode): string[] {
  return [...root.querySelectorAll("mark.agent-tint")].map((mark) => mark.textContent!);
}

describe("applyTint", () => {
  it("wraps a range's words in its own block, in order, and leaves chips and maths alone", () => {
    const root = document.createElement("div");
    root.innerHTML = block(1, "the twin and the twin") + block(3, 'kept <em>words</em> <span class="draft-cite">kept</span> <span class="katex">x</span> here');
    applyTint(root, [
      { line: 1, text: "twin and the twin", title: "Untouched since survey-writer wrote it" },
      { line: 3, text: "kept *words* here", title: "t" },
    ]);
    expect(marks(root)).toEqual(["twin", "and", "the", "twin", "kept", "words", "here"]);
    expect(root.querySelector("[data-line='1'] mark")?.getAttribute("title")).toBe("Untouched since survey-writer wrote it");
    expect(root.querySelector(".draft-cite mark, .katex mark")).toBeNull();
  });

  it("tints whole words only, never the letters inside a longer one", () => {
    const root = document.createElement("div");
    root.innerHTML = block(1, "The data a model gave");
    applyTint(root, [{ line: 1, text: "a model", title: "t" }]);
    expect(marks(root)).toEqual(["a", "model"]);
    expect(root.querySelector("p")!.textContent).toBe("The data a model gave");
    expect(root.querySelector("p")!.innerHTML.startsWith("The data <mark")).toBe(true);
  });

  it("skips a word the block no longer holds", () => {
    const root = document.createElement("div");
    root.innerHTML = block(1, "alpha beta");
    applyTint(root, [{ line: 1, text: "gamma beta", title: "t" }]);
    expect(marks(root)).toEqual(["beta"]);
  });

  it("clears every wrapper and puts the text back as it was", () => {
    const root = document.createElement("div");
    root.innerHTML = block(1, "alpha beta") + block(4, "gamma");
    applyTint(root, [{ line: 1, text: "alpha", title: "t" }, { line: 4, text: "gamma", title: "t" }]);
    clearTint(root);
    expect(marks(root)).toEqual([]);
    expect(root.innerHTML).toBe(block(1, "alpha beta") + block(4, "gamma"));
    expect(root.querySelector("p")!.childNodes).toHaveLength(1);
  });
});

let observer: ReturnType<typeof stubResizeObserver>;

const REPORT = {
  verb: "review retention",
  command: "c",
  version: "9",
  notice: "n",
  aid: "retention",
  draft: DRAFT,
  rows: [],
  total: { written: 2, kept: 1, percent: 50 },
  runs: [{ run: "002", skill: "survey-writer", taken_at: "2026-12-14T10:05:00" }],
  tint: [{ line: 1, start: 2, end: 7, run: "002", text: "Twins" }],
  counted: "c",
  written: {},
  notes: [],
};

describe("the Agent text toggle", () => {
  beforeEach(() => {
    observer = stubLanding();
  });

  afterEach(() => {
    tintOf(DRAFT).on = false;
    tintOf(DRAFT).problem = "";
    unmountAll();
  });

  it("tints the untouched agent words in Read view and takes the tint off again", async () => {
    const { fetcher } = await stepsAt(observer, 1440, { retention: REPORT }, "?step=content&mode=read");
    const toggle = document.querySelector<HTMLButtonElement>("[data-tint]")!;
    expect(toggle.getAttribute("aria-pressed")).toBe("false");
    toggle.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(fetcher.mock.calls.some(([path]) => String(path).startsWith("/api/review/retention?"))).toBe(true);
    expect(toggle.getAttribute("aria-pressed")).toBe("true");
    expect(marks(document)).toEqual(["Twins"]);
    expect(document.querySelector("mark.agent-tint")?.getAttribute("title")).toBe("Untouched since survey-writer wrote it");
    toggle.click();
    await settle();
    expect(marks(document)).toEqual([]);
  });

  it("goes off once the draft's text changes, and stays on while it does not", async () => {
    const text = { draft: DRAFT, text: "# Twins\n", expect: "e".repeat(64) };
    await stepsAt(observer, 1440, { retention: REPORT, text }, "?step=content&mode=read");
    const toggle = document.querySelector<HTMLButtonElement>("[data-tint]")!;
    toggle.click();
    await vi.dynamicImportSettled();
    await settle();
    const agent = useAgentStore();
    const gate = { kind: "gate", seq: 3, agent: null, draft: DRAFT, trigger: "call", call: null, verdict: 0, ok: true, files: [], problem: null, notes: [] };
    agent.items.push({ kind: "gate", key: 3, agent: null, gate } as never);
    await settle();
    expect(toggle.getAttribute("aria-pressed")).toBe("true");
    text.text = "# Twins grew\n";
    agent.items.push({ kind: "gate", key: 4, agent: null, gate } as never);
    await settle();
    expect(toggle.getAttribute("aria-pressed")).toBe("false");
    expect(marks(document)).toEqual([]);
  });

  it("says the server is not answering when it is offline", async () => {
    await stepsAt(observer, 1440, { retention: "offline" }, "?step=content&mode=read");
    document.querySelector<HTMLButtonElement>("[data-tint]")!.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(document.querySelector("[data-tint-problem]")?.textContent).toBe("The server is not answering.");
  });

  it("offers the agent-text tint outside Edit, and only for a Markdown draft", async () => {
    await mountWithApp(DraftToolbar, { draft: DRAFT, mode: "edit", fits: true, entry: null });
    await settle();
    expect(document.querySelector("[data-tint]")).toBeNull();
    unmountAll();
    await mountWithApp(DraftToolbar, { draft: "content/drafts/dt-overview/trust-chapter.tex", mode: "read", fits: true, entry: null });
    await settle();
    const tint = document.querySelector<HTMLButtonElement>("[data-tint]")!;
    expect(tint.getAttribute("aria-disabled")).toBe("true");
    expect(tint.title).toBe("Markdown drafts only");
    tint.click();
    await settle();
    expect(tint.getAttribute("aria-pressed")).toBe("false");
  });

  it("names the problem when the report cannot be read", async () => {
    await stepsAt(observer, 1440, { retention: 500 }, "?step=content&mode=read");
    document.querySelector<HTMLButtonElement>("[data-tint]")!.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(document.querySelector("[data-tint-problem]")).not.toBeNull();
  });
});
