import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import CarryDialog from "@/carry/CarryDialog.vue";
import type { Picked } from "@/carry/where";
import { bufferKey, buffers } from "@/editor/buffers";
import { useConsoleStore } from "@/stores/console";

import { settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { bodies, CHAPTER, carried, conflict, NOTES, ONE, plan, server, SURVEY, targets, TRUST } from "./carry-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

const PLAN = "/api/draft/carry/plan";
const APPLY = "/api/draft/carry/apply";
const SECTION: Picked = { kind: "section", value: ONE };
const CLASH = { choice: "figure clash", subject: "figures/sync-loop", taken: "rename", default: true, flag: "--on-clash", others: ["reuse", "omit"] };
const CITED = { choice: "cited outside the selection", subject: "table strategies", taken: "bring", default: true, flag: "--on-ref", others: ["cut", "leave"] };

beforeEach(() => {
  stubResizeObserver();
  withToken();
  buffers.clear();
});
afterEach(unmountAll);

async function dialog(props: { picked?: Picked; move?: boolean; moveBlocked?: string | null } = {}) {
  const open = ref(true);
  const done = vi.fn();
  await mountWithApp({
    setup: () => () => h(CarryDialog, { source: SURVEY, picked: SECTION, move: false, moveBlocked: null, ...props, open: open.value, "onUpdate:open": (next: boolean) => (open.value = next), onDone: done }),
  });
  await settle();
  return { open, done };
}

function find(selector: string): HTMLElement {
  return document.querySelector<HTMLElement>(`[data-carry-dialog] ${selector}`)!;
}

function text(selector = ""): string {
  return (selector ? find(selector) : document.querySelector("[data-carry-dialog]")!).textContent!.replace(/\s+/g, " ").trim();
}

function input(selector: string): HTMLInputElement {
  return find(selector) as HTMLInputElement;
}

function button(name: string): HTMLButtonElement {
  return [...document.querySelectorAll<HTMLButtonElement>("[data-carry-dialog] button")].find((found) => found.textContent!.trim() === name)!;
}

async function choose(selector: string): Promise<void> {
  input(selector).click();
  await settle();
}

async function press(name: string): Promise<void> {
  button(name).click();
  await settle();
}

describe("choosing where a carry goes", () => {
  it("lists the targets that can take it, with genre and dialect, and the rest disabled with their reason", async () => {
    server({ "/api/draft/carry/targets": [{ body: targets() }] });
    await dialog();
    expect(document.querySelector("[data-carry-dialog]")!.getAttribute("data-step")).toBe("where");
    const rows = [...document.querySelectorAll("[data-target-row]")].map((row) => [row.textContent!.replace(/\s+/g, " ").trim(), row.querySelector("input")!.disabled]);
    expect(rows).toEqual([
      ["dt-overview/staleness-chapter.md textbook-chapter en-GB shares figures/ with survey.md", false],
      ["other-topic/notes.md", false],
      [`dt-overview/trust-chapter.tex — ${targets().ineligible[0]!.reason}`, true],
    ]);
    expect(input(`input[value="${CHAPTER}"]`).checked).toBe(true);
    expect([...document.querySelectorAll("[data-gap]")].map((gap) => gap.textContent!.trim())).toEqual([
      "insert here, before “3.1 Motivation”",
      "insert here, before “3.2 Definitions”",
      "at the end",
      "where outline.md declares “Coming next”, not written yet",
      "where outline.md declares “Last of all”, not written yet",
    ]);
    expect(input('input[value="end"]').checked).toBe(true);
    expect(text("[data-carry-footer]")).toBe("Nothing is written until you confirm on the review step.");
    await choose('input[value="before:3.1 Motivation"]');
    await choose('input[value="end"]');
    expect(input('input[value="end"]').checked).toBe(true);
    await choose('[data-kind="move"]');
    expect(text("h2")).toBe("Move section to another draft");
    await choose('[data-kind="copy"]');
    await choose(`input[value="${NOTES}"]`);
    expect(document.querySelectorAll("[data-gap]")).toHaveLength(1);
  });

  it("disables a target with unsaved text, and Move while the agent writes the source", async () => {
    buffers.set(bufferKey(CHAPTER), { text: "x", expect: "e" });
    server({ "/api/draft/carry/targets": [{ body: targets() }] });
    await dialog({ move: true, moveBlocked: "The agent is writing this draft. Stop its turn or wait." });
    expect(input(`input[value="${CHAPTER}"]`).disabled).toBe(true);
    expect(text("[data-target-row]")).toContain("Save first: it has unsaved changes in the editor.");
    expect(input(`input[value="${NOTES}"]`).checked).toBe(true);
    expect([input('[data-kind="move"]').disabled, input('[data-kind="copy"]').checked]).toEqual([true, true]);
    expect(text("#carry-move-blocked")).toBe("Move: The agent is writing this draft. Stop its turn or wait.");
  });

  it("says why the source cannot be carried from, and why the targets could not load", async () => {
    server({ "/api/draft/carry/targets": [{ body: targets({ eligible: false, reason: "survey.md has no dossier.", targets: [] }) }] });
    await dialog();
    expect(text('[role="alert"]')).toBe("survey.md has no dossier.");
    expect(find("[data-carry-next]").hasAttribute("disabled")).toBe(true);
    unmountAll();
    server({ "/api/draft/carry/targets": [conflict("The draft moved.")] });
    await dialog();
    expect(text("[data-carry-problem]")).toBe("The draft moved.");
    expect(document.querySelector("[data-target-row]")).toBeNull();
    unmountAll();
    server({ "/api/draft/carry/targets": [{ body: targets({ targets: [] }) }] });
    const { open } = await dialog();
    expect([document.querySelector("[data-gap]"), find("[data-carry-next]").hasAttribute("disabled")]).toEqual([null, true]);
    await press("Close");
    expect(open.value).toBe(false);
  });

  it("keeps the dialog open on Cancel's close only, and on a plan the core refuses", async () => {
    server({ "/api/draft/carry/targets": [{ body: targets() }], [PLAN]: [conflict("survey.md has no heading.")] });
    const { open } = await dialog({ picked: { kind: "blocks", value: "4-9" } });
    expect(text("h2")).toBe("Copy blocks to another draft");
    expect(text()).toContain("From survey.md: lines 4–9.");
    await press("Next →");
    expect([text("[data-carry-problem]"), document.querySelector("[data-carry-dialog]")!.getAttribute("data-step")]).toEqual(["survey.md has no heading.", "where"]);
    await press("Cancel");
    expect(open.value).toBe(false);
  });
});

describe("the choices and the review", () => {
  it("asks each choice once with its default taken, re-plans on an answer, and goes back the way it came", async () => {
    const fetcher = server({ "/api/draft/carry/targets": [{ body: targets() }], [PLAN]: [{ body: plan({ choices: [CLASH, { ...CLASH, subject: "figures/b" }, CITED] }) }], "/api/draft/figure": [{ body: "[asset] <-> [twin]" }] });
    await dialog();
    await choose('input[value="before:3.2 Definitions"]');
    await press("Next →");
    expect(text("h2")).toBe("1 choice to confirm");
    expect([...document.querySelectorAll("[data-choice]")].map((found) => found.getAttribute("data-flag"))).toEqual(["on_clash"]);
    expect(text("[data-choice] legend")).toBe("1 · A different file of the same name is already beside the target: figures/sync-loop, figures/b");
    expect(input('[data-choice] input[value="rename"]').checked).toBe(true);
    expect(text("[data-choice] label")).toContain("(default)");
    await choose('[data-choice] input[value="omit"]');
    expect(bodies(fetcher, PLAN).map((body) => [body.before, body.on_clash])).toEqual([["3.2 Definitions", undefined], ["3.2 Definitions", "omit"]]);
    await press("Continue to review");
    expect(text("h2")).toBe("Review what travels");
    await press("← Back");
    expect(text("h2")).toBe("1 choice to confirm");
    await press("← Back");
    expect(document.querySelector("[data-carry-dialog]")!.getAttribute("data-step")).toBe("where");
    await press("Next →");
    expect(bodies(fetcher, PLAN).at(-1)!.on_clash).toBeUndefined();
    expect(text("h2")).toBe("1 choice to confirm");
    fetcher.mockClear();
    server({ [PLAN]: [{ body: plan({ choices: [CLASH, { ...CLASH, flag: "--on-math-conflict", subject: "`tau`", taken: "target" }] }) }] });
    await choose('[data-choice] input[value="reuse"]');
    expect(text("h2")).toBe("2 choices to confirm");
  });

  async function reviewed() {
    const warned = plan({ choices: [CITED], warnings: ["“DT” is used before it is defined."], math: ["`tau` → \\tau"], outline: ["1. Introduction"], selection: { ...plan().selection, snapped: true } });
    const left = { ...warned, choices: [{ ...CITED, taken: "leave" }] };
    const fetcher = server({ "/api/draft/carry/targets": [{ body: targets() }], [PLAN]: [{ body: warned }, { body: left }], "/api/draft/figure": [{ body: "[asset] <-> [twin]" }] });
    await dialog();
    await press("Next →");
    return fetcher;
  }

  it("shows what travels: the text, the figure's twin, the citations, the dossier writes and the checks", async () => {
    await reviewed();
    expect(text("[data-where]")).toBe("Copy to staleness-chapter.md, at the end");
    expect(text('[data-review="text"] h3')).toBe("Text · 3 blocks");
    expect(text('[data-review="text"] pre')).toContain(`## ${ONE}`);
    expect(document.querySelector("[data-snapped]")).not.toBeNull();
    expect(text("[data-twin]")).toBe("[asset] <-> [twin]");
    expect(text('[data-review="files"]')).toContain("already in the shared figures/ folder");
    expect(text('[data-review="citations"]')).toContain("sample_dt_overview_2024 rejected in the target: its row is removed, and the evidence block copied");
    expect(text('[data-review="citations"]')).toContain("The target's reason: off topic (logged in revisions.md)");
    expect(text('[data-review="citations"]')).toContain("sample_dt_sync_2023 already kept; the target's block stays");
    expect(text('[data-review="writes"]')).toContain("dt-overview/staleness-chapter/revisions.md one entry appended");
    expect(text("[data-glossary]")).toBe("Glossary terms: ✓ Digital twin");
    expect(text('[data-review="writes"]')).toContain("outline.md entries: 1. Introduction");
    expect(text('[data-review="writes"]')).toContain("The target is snapshotted first");
    expect(text('[data-review="math"] h3')).toBe("Mathematics · 1 math.md row");
    expect(text('[data-review="math"] li')).toBe("`tau` → \\tau");
    expect([...document.querySelectorAll('[data-review="checks"] li')].map((found) => found.textContent!.trim())).toEqual(["✓ The gate passes: 6 citations", "! “DT” is used before it is defined."]);
    expect(text("[data-carry-footer]")).toBe("Writes: staleness-chapter.md, and 2 dossier files");
  });

  it("re-plans when a brought block's tick changes, and starts the ticks afresh from a new target", async () => {
    const fetcher = await reviewed();
    input("[data-brought]").click();
    await settle();
    expect(bodies(fetcher, PLAN).at(-1)!.refs).toEqual({ "table strategies": "leave" });
    expect(text('[data-review="brought"]')).toContain("(left behind: its reference prints unresolved)");
    input("[data-brought]").click();
    await settle();
    expect(bodies(fetcher, PLAN).at(-1)!.refs).toEqual({ "table strategies": "bring" });
    await press("← Back");
    await press("Next →");
    expect(bodies(fetcher, PLAN).at(-1)!.refs).toEqual({});
  });

  it("names a move's two drafts, one dossier file, a single citation and a figure with no twin", async () => {
    const moved = plan({ kind: "move", citations: 1, citekeys: [plan().citekeys[1]!], reopened: [], writes: [{ path: "content/dossiers/dt-overview/survey/evidence.md", action: "create" }, { path: CHAPTER, action: "write" }, { path: SURVEY, action: "write" }], glossary: [], math: ["a", "b"], text: "One.\n" });
    server({ "/api/draft/carry/targets": [{ body: targets() }], [PLAN]: [{ body: moved }], "/api/draft/figure": [() => Promise.reject(new Error("gone"))] });
    await dialog({ move: true });
    await press("Next →");
    expect(text("[data-twin]")).toBe("(no .txt twin)");
    expect(text('[data-review="text"] h3')).toBe("Text · 1 block");
    expect(text('[data-review="citations"] h3')).toBe("Citations · 1 citekey, all in the ledger");
    expect(text('[data-review="writes"] h3')).toBe("Dossier writes in staleness-chapter.md and survey.md");
    expect(text('[data-review="writes"]')).toContain("survey/evidence.md created");
    expect(text('[data-review="writes"]')).toContain("Both drafts are snapshotted first");
    expect(text('[data-review="checks"]')).toContain("1 citation");
    expect(text("[data-carry-footer]")).toBe("Writes: staleness-chapter.md and survey.md, and 1 dossier file");
    expect(text('[data-review="math"] h3')).toBe("Mathematics · 2 math.md rows");
    expect(button("Move now")).toBeTruthy();
  });
});

describe("applying a carry", () => {
  it("sends the selection, the answers and the fingerprints, logs the command and hands the answer on", async () => {
    const fetcher = server({ "/api/draft/carry/targets": [{ body: targets() }], [PLAN]: [{ body: plan({ files: [] }) }], [APPLY]: [{ body: carried() }] });
    const { open, done } = await dialog();
    await choose('input[value="outline:Coming next"]');
    await press("Next →");
    await press("Copy now");
    expect(bodies(fetcher, APPLY)).toEqual([{ source: SURVEY, target: CHAPTER, section: ONE, before: "3.2 Definitions", move: false, refs: {}, expect: plan().expect }]);
    expect([open.value, done.mock.calls[0]![0].carry]).toEqual([false, "20261214-101500-ab12"]);
    const logged = useConsoleStore().entries.at(-1)!;
    expect(logged.command).toBe(`chitragupta draft carry ${SURVEY} ${CHAPTER} --section '${ONE}' --end`);
    expect(logged.text).toBe("Carry 20261214-101500-ab12: 3 blocks · 1 figure marker · 2 citekeys · 1 paper reopened · gate passed.\nSnapshots: 001-carry-before-20261214-101500-cd34.");
  });

  it("puts a carry where outline.md declares a section with nothing written after it at the end", async () => {
    const fetcher = server({ "/api/draft/carry/targets": [{ body: targets() }], [PLAN]: [{ body: plan({ files: [] }) }] });
    await dialog();
    await choose('input[value="outline:Last of all"]');
    await press("Next →");
    expect(bodies(fetcher, PLAN)[0]!.end).toBe(true);
  });

  it("shows a stale carry's message and plans it again on request, and any other refusal as it came", async () => {
    const fetcher = server({ "/api/draft/carry/targets": [{ body: targets() }], [PLAN]: [{ body: plan({ files: [] }) }], [APPLY]: [conflict("staleness-chapter.md changed since the carry was shown; nothing was written. Look at it again."), { status: 500, body: null }] });
    const { done } = await dialog();
    await press("Next →");
    await press("Copy now");
    expect(text("[data-carry-problem]")).toContain("changed since the carry was shown");
    expect(find("[data-carry-apply]").hasAttribute("disabled")).toBe(true);
    await press("Look at it again");
    expect(bodies(fetcher, PLAN)).toHaveLength(2);
    expect(document.querySelector("[data-replan]")).toBeNull();
    await press("Copy now");
    expect(text("[data-carry-problem]")).toBe("The list could not load (500).");
    expect(document.querySelector("[data-replan]")).toBeNull();
    expect(done).not.toHaveBeenCalled();
    expect(TRUST).toContain(".tex");
  });
});
