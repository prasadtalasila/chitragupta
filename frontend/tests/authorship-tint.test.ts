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
      { line: 1, text: "twin and the twin", kind: "word", title: "Untouched since survey-writer wrote it", author: "agents", hue: 0 },
      { line: 3, text: "kept *words* here", kind: "word", title: "t", author: "agents", hue: 0 },
    ], ["agents"]);
    expect(marks(root)).toEqual(["twin", "and", "the", "twin", "kept", "words", "here"]);
    expect(root.querySelector("[data-line='1'] mark")?.getAttribute("title")).toBe("Untouched since survey-writer wrote it");
    expect(root.querySelector(".draft-cite mark, .katex mark")).toBeNull();
  });

  it("tints whole words only, never the letters inside a longer one", () => {
    const root = document.createElement("div");
    root.innerHTML = block(1, "The data a model gave");
    applyTint(root, [{ line: 1, text: "a model", kind: "word", title: "t", author: "agents", hue: 0 }], ["agents"]);
    expect(marks(root)).toEqual(["a", "model"]);
    expect(root.querySelector("p")!.textContent).toBe("The data a model gave");
    expect(root.querySelector("p")!.innerHTML.startsWith("The data <mark")).toBe(true);
  });

  it("skips a word the block no longer holds", () => {
    const root = document.createElement("div");
    root.innerHTML = block(1, "alpha beta");
    applyTint(root, [{ line: 1, text: "gamma beta", kind: "word", title: "t", author: "agents", hue: 0 }], ["agents"]);
    expect(marks(root)).toEqual(["beta"]);
  });

  it("clears every wrapper and puts the text back as it was", () => {
    const root = document.createElement("div");
    root.innerHTML = block(1, "alpha beta") + block(4, "gamma");
    applyTint(root, [{ line: 1, text: "alpha", kind: "word", title: "t", author: "agents", hue: 0 }, { line: 4, text: "gamma", kind: "word", title: "t", author: "agents", hue: 0 }], ["agents"]);
    clearTint(root);
    expect(marks(root)).toEqual([]);
    expect(root.innerHTML).toBe(block(1, "alpha beta") + block(4, "gamma"));
    expect(root.querySelector("p")!.childNodes).toHaveLength(1);
  });
});

describe("applyTint on whole units", () => {
  const tex = (source: string) => `<span class="katex"><math><annotation encoding="application/x-tex">${source}</annotation></math></span>`;

  it("tints the maths a range holds, never the person's beside it", () => {
    const root = document.createElement("div");
    root.innerHTML = block(1, `mine ${tex("x")} then ${tex("a + b")} holds`);
    applyTint(root, [{ line: 1, kind: "word", text: "then $a + b$ holds", title: "t", author: "agents", hue: 0 }], ["agents"]);
    expect(marks(root)).toEqual(["then", "holds"]);
    const [mine, agents] = [...root.querySelectorAll(".katex")];
    expect(mine!.className).toBe("katex");
    expect(agents!.className).toBe("katex agent-tint-block");
    expect(agents!.getAttribute("title")).toBe("t");
    clearTint(root);
    expect(agents!.outerHTML).toBe(tex("a + b"));
  });

  it("skips maths the block no longer holds", () => {
    const root = document.createElement("div");
    root.innerHTML = block(1, `then ${tex("x")} holds`);
    applyTint(root, [{ line: 1, kind: "word", text: "then $y$ holds", title: "t", author: "agents", hue: 0 }], ["agents"]);
    expect(marks(root)).toEqual(["then", "holds"]);
    expect(root.querySelector(".agent-tint-block")).toBeNull();
  });

  it("marks an equation, a code block and a figure whole, and clears them", () => {
    const root = document.createElement("div");
    root.innerHTML =
      block(1, "alpha") +
      '<pre data-line="3"><code>E</code></pre><blockquote data-line="6"><pre data-line="6"><code>x</code></pre></blockquote><figure data-line="9"></figure>';
    const before = root.innerHTML;
    applyTint(root, [
      { line: 3, kind: "equation", text: "", title: "Created by survey-writer", author: "agents", hue: 0 },
      { line: 6, kind: "code", text: "", title: "Created by survey-writer", author: "agents", hue: 0 },
      { line: 9, kind: "figure", text: "", title: "Created by survey-writer", author: "agents", hue: 0 },
      { line: 40, kind: "code", text: "", title: "Created by survey-writer", author: "agents", hue: 0 },
    ], ["agents"]);
    const whole = [...root.querySelectorAll(".agent-tint-block")];
    expect(whole.map((found) => found.tagName)).toEqual(["PRE", "PRE", "FIGURE"]);
    expect(new Set(whole.map((found) => found.getAttribute("title")))).toEqual(new Set(["Created by survey-writer"]));
    clearTint(root);
    expect(root.innerHTML).toBe(before);
  });
});

let observer: ReturnType<typeof stubResizeObserver>;

const REPORT = {
  verb: "review authorship",
  command: "c",
  version: "9",
  notice: "n",
  aid: "authorship",
  draft: DRAFT,
  rows: [
    { author: "person", words: 1, equations: 0, code: 0, figures: 0, written: 1, kept: 1, share: 50, declared: 0 },
    { author: "agents", words: 1, equations: 0, code: 0, figures: 0, written: 2, kept: 1, share: 50, declared: 0 },
  ],
  units: 2,
  tint: [{ line: 1, start: 2, end: 7, kind: "word", skill: "survey-writer", text: "Twins", author: "agents", declared: false }],
  counted: "c",
  written: {},
  notes: [],
};

describe("the Contributors toggle", () => {
  beforeEach(() => {
    observer = stubLanding();
  });

  afterEach(() => {
    tintOf(DRAFT).on = false;
    tintOf(DRAFT).problem = "";
    unmountAll();
  });

  it("tints the untouched agent words in Read view and takes the tint off again", async () => {
    const { fetcher } = await stepsAt(observer, 1440, { authorship: REPORT }, "?step=content&mode=read");
    const toggle = document.querySelector<HTMLButtonElement>("[data-tint]")!;
    expect(toggle.getAttribute("aria-pressed")).toBe("false");
    expect(toggle.getAttribute("data-variant")).toBe("outline");
    toggle.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(fetcher.mock.calls.some(([path]) => String(path).startsWith("/api/review/authorship?"))).toBe(true);
    expect(toggle.getAttribute("aria-pressed")).toBe("true");
    expect(toggle.getAttribute("data-variant")).toBe("default");
    expect(marks(document)).toEqual(["Twins"]);
    expect(document.querySelector("mark.agent-tint")?.getAttribute("title")).toBe("Untouched since survey-writer wrote it");
    toggle.click();
    await settle();
    expect(marks(document)).toEqual([]);
  });

  it("says who created a whole unit, not that it is untouched", async () => {
    const tint = [{ line: 1, start: 0, end: 7, kind: "code", skill: "survey-writer", text: "", author: "agents", declared: false }];
    await stepsAt(observer, 1440, { authorship: { ...REPORT, tint } }, "?step=content&mode=read");
    document.querySelector<HTMLButtonElement>("[data-tint]")!.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(document.querySelector(".agent-tint-block")?.getAttribute("title")).toBe("Created by survey-writer");
  });

  it.each([
    ["ben", "word", "", "Written by ben (declared)"],
    ["ben", "equation", "", "Created by ben (declared)"],
    ["ben", "figure", "", "Created by ben (declared)"],
    ["agents", "word", "", "Written by an agent (declared)"],
    ["agents", "code", "", "Created by an agent (declared)"],
    ["person", "word", "", "Written by someone with no name set (declared)"],
  ])("says that %s's %s was declared, not recorded", async (author, kind, skill, title) => {
    const tint = [{ line: 1, start: 0, end: 5, kind, skill, text: "Twins", author, declared: true }];
    const rows = [...REPORT.rows, { ...REPORT.rows[0], author: "ben" }];
    await stepsAt(observer, 1440, { authorship: { ...REPORT, rows, tint } }, "?step=content&mode=read");
    document.querySelector<HTMLButtonElement>("[data-tint]")!.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(tintOf(DRAFT).ranges.map((range) => range.title)).toEqual([title]);
  });

  it("goes off once the draft's text changes, and stays on while it does not", async () => {
    const text = { draft: DRAFT, text: "# Twins\n", expect: "e".repeat(64) };
    await stepsAt(observer, 1440, { authorship: REPORT, text }, "?step=content&mode=read");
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
    await stepsAt(observer, 1440, { authorship: "offline" }, "?step=content&mode=read");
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
    expect(tint.title).toContain("Markdown drafts only");
    expect(document.getElementById(tint.getAttribute("aria-describedby")!)!.textContent).toBe("Markdown drafts only");
    tint.click();
    await settle();
    expect(tint.getAttribute("aria-pressed")).toBe("false");
  });

  it("names the problem when the report cannot be read", async () => {
    await stepsAt(observer, 1440, { authorship: 500 }, "?step=content&mode=read");
    document.querySelector<HTMLButtonElement>("[data-tint]")!.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(document.querySelector("[data-tint-problem]")).not.toBeNull();
  });
});
