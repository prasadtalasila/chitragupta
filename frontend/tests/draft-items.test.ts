import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Item } from "@/agent/reduce";
import { gateReport, rollbackNote } from "@/agent/report";
import type { GateEvent, GateFile, RollbackEvent } from "@/api/generated/webapp/agent-event";
import { useShellStore } from "@/stores/shell";

import { button, pane, paneText, promptBox, settle } from "./agent-dom";
import { stubResizeObserver, unmountAll } from "./helpers";

const DRAFT = "content/drafts/dt-overview/survey.md";
const NAME = "survey.md";

function file(fields: Partial<GateFile> = {}): GateFile {
  return { path: DRAFT, ok: false, citations: 4, unknown: [{ line: 12, citekey: "<citekey>", status: null }], outside: null, said: "1 of 4 citations is not a parsed paper in your corpus: sample_dt_sync_2023", ...fields };
}

function gate(fields: Partial<GateEvent> = {}): GateEvent {
  return {
    kind: "gate", seq: 7, agent: null, draft: DRAFT, trigger: "call", call: "toolu_1", verdict: 1, ok: false,
    files: [file()], problem: null, notes: [], ...fields,
  };
}

function rollback(fields: Partial<RollbackEvent> = {}): RollbackEvent {
  return {
    kind: "rollback", seq: 9, agent: null, draft: DRAFT,
    restored_from: "webapp-bind-20261202-101500-ab12",
    saved_as: "webapp-before-rollback-20261202-102000-cd34",
    restored: [DRAFT, "content/drafts/dt-overview/figures/loop.tex"],
    left: [], ...fields,
  };
}

function items(...listed: Item[]) {
  return { items: listed };
}

function prompts(fetcher: ReturnType<typeof vi.fn>): unknown[] {
  return fetcher.mock.calls.filter(([path]) => path === "/api/agent/prompt");
}

async function frame() {
  await settle();
  await new Promise((done) => requestAnimationFrame(done));
  await settle();
}

let fetcher: ReturnType<typeof vi.fn>;

beforeEach(() => {
  stubResizeObserver();
  fetcher = vi.fn(() => new Promise(() => undefined));
  vi.stubGlobal("fetch", fetcher);
});

afterEach(unmountAll);

describe("the scope line", () => {
  it("names the draft the person let the agent write, and says when it reads only again", async () => {
    await pane(items({ kind: "scope", key: 3, agent: null, draft: DRAFT }, { kind: "scope", key: 4, agent: null, draft: null }));
    const lines = [...document.querySelectorAll('[data-item="scope"]')].map((line) => line.textContent?.replace(/\s+/g, " ").trim());
    expect(lines).toEqual([`You let the agent write ${NAME}.`, "No draft: the agent reads only."]);
    expect(document.querySelector('[data-item="scope"] [title]')?.getAttribute("title")).toBe(DRAFT);
  });
});

describe("a gate item", () => {
  it("is one quiet line when the gate passes, with no button", async () => {
    await pane(items({ kind: "gate", key: 7, agent: null, gate: gate({ ok: true, verdict: 0, files: [file({ ok: true, unknown: [] })], notes: ["a note"] }) }));
    const item = document.querySelector('[data-item="gate"]') as HTMLElement;
    expect(item.textContent?.replace(/\s+/g, " ").trim()).toBe(`The citation check passed on ${NAME}.`);
    expect(item.querySelector("details, button")).toBeNull();
  });

  it("is open on a failure, listing each citekey not in the ledger with its line, and what else the gate said", async () => {
    const failed = gate({
      problem: "The ledger could not be read.",
      files: [
        file({ unknown: [{ line: 12, citekey: "<citekey>", status: null }, { line: 30, citekey: "sample_dt_sync_2023", status: "ignored" }] }),
        file({ path: "content/drafts/dt-overview/notes.md", unknown: [], outside: "It is outside content/drafts/.", said: "It is outside content/drafts/." }),
        file({ path: "content/drafts/dt-overview/ok.md", ok: true, unknown: [] }),
      ],
      notes: ["The gate ran at a version no hook saw."],
    });
    await pane(items({ kind: "gate", key: 7, agent: null, gate: failed }));
    const details = document.querySelector('[data-item="gate"] details') as HTMLDetailsElement;
    expect(details.open).toBe(true);
    expect(details.querySelector("summary")?.textContent?.replace(/\s+/g, " ").trim()).toBe(`The citation check failed on ${NAME}`);
    const keys = [...details.querySelectorAll("li")].map((li) => li.textContent?.replace(/\s+/g, " ").trim());
    expect(keys).toEqual(["Line 12: <citekey>", "Line 30: sample_dt_sync_2023 (ignored)", "The gate ran at a version no hook saw."]);
    expect(details.querySelector("ul")?.getAttribute("aria-label")).toBe(`Citekeys that are not parsed papers in your corpus, in ${DRAFT}`);
    expect(details.textContent).toContain("The ledger could not be read.");
    expect(details.textContent).toContain("It is outside content/drafts/.");
    expect(details.textContent).not.toContain("ok.md");
  });

  it("fills the prompt box with the report on Send to the agent, and sends nothing", async () => {
    const { agent } = await pane({ ...items({ kind: "gate", key: 7, agent: null, gate: gate() }), draftText: "First," });
    button("Send to the agent").click();
    await frame();
    expect(agent.draftText).toBe(`First,\n\n${gateReport(gate())}`);
    expect(promptBox().value).toBe(agent.draftText);
    expect(useShellStore().said).toBe("Citation report added to the prompt");
    expect(prompts(fetcher)).toEqual([]);
    expect(paneText()).not.toContain("You:");
  });
});

describe("the gate report", () => {
  it("names the draft, each key and line, any problem, and says to use only a key the search returns", () => {
    const report = gateReport(gate({
      problem: "The ledger could not be read.",
      files: [
        file({ unknown: [{ line: 30, citekey: "sample_dt_sync_2023", status: "ignored" }], outside: "It is outside content/drafts/.", said: "It is outside content/drafts/." }),
        file({ path: "content/drafts/dt-overview/ok.md", ok: true, unknown: [] }),
      ],
    }));
    expect(report).toBe([
      `The citation gate failed on ${DRAFT}:`,
      "The ledger could not be read.",
      `- ${DRAFT}, line 30: sample_dt_sync_2023 (ignored)`,
      `- ${DRAFT}: It is outside content/drafts/.`,
      "Use only a citekey that python -m chitragupta.draft retrieve search returns, or take out the claim.",
      "",
    ].join("\n"));
    expect(gateReport(gate())).toContain(`- ${DRAFT}, line 12: <citekey>\n`);
  });
});

describe("a rollback item", () => {
  it("says what was restored from where, where the replaced state went, and that the agent has not been told", async () => {
    await pane(items({ kind: "rollback", key: 9, agent: null, rollback: rollback({ left: ["content/drafts/dt-overview/figures/new.tex"] }) }));
    const item = document.querySelector('[data-item="rollback"]') as HTMLElement;
    const text = item.textContent?.replace(/\s+/g, " ") ?? "";
    expect(text).toContain(`You rolled ${NAME} back to webapp-bind-20261202-101500-ab12.`);
    expect(text).toContain("What it replaced is saved as webapp-before-rollback-20261202-102000-cd34.");
    expect(item.querySelector("summary")?.textContent).toBe("Restored 2 files");
    expect(text).toContain("Made since you bound it, and left as they are:");
    expect(item.querySelectorAll("ul")[1]?.textContent).toBe("content/drafts/dt-overview/figures/new.tex");
    expect(text).toContain("The agent has not been told.");
  });

  it("says one file, and nothing about files left when there are none", async () => {
    await pane(items({ kind: "rollback", key: 9, agent: null, rollback: rollback({ restored: [DRAFT] }) }));
    const item = document.querySelector('[data-item="rollback"]') as HTMLElement;
    expect(item.querySelector("summary")?.textContent).toBe("Restored 1 file");
    expect(item.textContent).not.toContain("left as they are");
  });

  it("fills the prompt box with a note on Tell the agent, and sends nothing", async () => {
    const { agent } = await pane(items({ kind: "rollback", key: 9, agent: null, rollback: rollback() }));
    button("Tell the agent").click();
    await frame();
    expect(agent.draftText).toBe(rollbackNote(rollback()));
    expect(useShellStore().said).toBe("Note added to the prompt");
    expect(prompts(fetcher)).toEqual([]);
  });
});

describe("the rollback note", () => {
  it("names the snapshots, lists the files left, and asks the agent to read the draft again", () => {
    expect(rollbackNote(rollback({ left: ["a.tex", "b.tex"] }))).toBe([
      `I rolled ${DRAFT} back to webapp-bind-20261202-101500-ab12, the snapshot taken when I let you write it.`,
      "What it replaced is saved as webapp-before-rollback-20261202-102000-cd34.",
      "Files made since then are left as they are: a.tex, b.tex.",
      "Read the draft again before you change it.",
      "",
    ].join("\n"));
    expect(rollbackNote(rollback())).not.toContain("left as they are");
  });
});
