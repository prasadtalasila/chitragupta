import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import { useAgentStore } from "@/stores/agent";
import { useConsoleStore } from "@/stores/console";
import { useShellStore } from "@/stores/shell";

import { SESSION } from "./agent-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { button, expectNoNumberedReference, settle, stubLanding, text } from "./landing-dom";
import { DRAFT, KEY, stepsAnswer, stepsEntry } from "./steps-data";
import { calls, stages, stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

function rail(): HTMLElement {
  return document.querySelector('nav[aria-label="Draft steps"]')!;
}

function stage(name: string): HTMLButtonElement {
  return [...rail().querySelectorAll<HTMLButtonElement>("[data-stage]")].find((found) => found.textContent!.includes(name))!;
}

describe("the draft steps at 1440px", () => {
  it("draws every stage and task as the payload says, the current one marked", async () => {
    await stepsAt(observer);
    expect(stages()).toEqual([
      "✓1. Scope, done",
      "✓2. Evidence, done",
      "–3. Outline, not used",
      "▸4. Draft, current",
      "○5. Check, pending",
      "○6. Output, pending",
    ]);
    expect(stage("Draft").getAttribute("aria-current")).toBe("step");
    expect(stage("Scope").getAttribute("aria-current")).toBeNull();
    expect(stage("Draft").getAttribute("aria-expanded")).toBe("true");
    expect(rail().textContent).toContain("Survey · steps");
    expect(document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent).toBe("Home▸Survey▸Twins at a glance");
    expect(document.querySelector('nav[aria-label="Breadcrumb"] a')?.textContent).toBe("Home");
    expect([...document.querySelectorAll("h2")].map((found) => found.textContent?.trim())).toContain("Twins at a glance");
    expect(document.querySelector('[data-task="write"]')?.textContent).toContain("Evidence for write.");
    expectNoNumberedReference();
  });

  it("opens a stage on a click, closes it on a second, and moves along the rail by key", async () => {
    const { router } = await stepsAt(observer);
    stage("Check").click();
    await settle();
    expect(router.currentRoute.value.query.step).toBe("report");
    expect(rail().textContent).not.toContain("Runs:");
    expect(rail().textContent).toContain("Task gate (unknown)");
    stage("Check").click();
    await settle();
    expect(stage("Check").getAttribute("aria-expanded")).toBe("false");
    stage("Scope").focus();
    stage("Scope").dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
    expect(document.activeElement).toBe(stage("Evidence"));
    stage("Evidence").dispatchEvent(new KeyboardEvent("keydown", { key: "End", bubbles: true }));
    expect(document.activeElement).toBe(stage("Output"));
    stage("Output").dispatchEvent(new KeyboardEvent("keydown", { key: "x", bubbles: true }));
    expect(document.activeElement).toBe(stage("Output"));
  });

  it("starts at the step an old link names, as the step it became, and binds nothing on arriving", async () => {
    const { fetcher, router } = await stepsAt(observer, 1440, {}, "?step=check");
    expect(router.currentRoute.value.query.step).toBe("report");
    expect([...document.querySelectorAll('[data-pane="rail"] h3')].at(-1)?.textContent).toContain("Check");
    expect(text()).toContain("The gate: FAIL, 4 citations.");
    expect(text()).toContain("2 open in the agenda filed 2026-12-01T10:00:00.");
    expect(text()).toContain("The draft changed after this agenda was filed.");
    expect(calls(fetcher, "/api/agent/scope")).toBe(0);
    expect(button("Hand to agent")).toBeDefined();
  });

  it("says the gate's problem, or a passing gate, and no agenda", async () => {
    const entry = stepsEntry({ gate: null, gate_problem: "No ledger at content/ledger.sqlite.", agenda: null });
    await stepsAt(observer, 1440, { steps: stepsAnswer(entry) }, "?step=check");
    expect(text()).toContain("The gate: No ledger at content/ledger.sqlite.");
    expect(text()).not.toContain("open in the agenda");
    unmountAll();
    observer = stubLanding();
    const passing = stepsEntry({ gate: { path: DRAFT, ok: true, citations: 3, unknown: [], outside: null }, gate_problem: null });
    await stepsAt(observer, 1440, { steps: stepsAnswer({ ...passing, agenda: { ...passing.agenda!, older_than_draft: false } }) }, "?step=check");
    expect(text()).toContain("The gate: OK, 3 citations.");
    expect(text()).not.toContain("The draft changed after");
  });

  it("puts the step's actions above the step's tasks, below the rail", async () => {
    await stepsAt(observer, 1440, {}, "?step=output");
    const actions = document.querySelector('[role="group"][aria-label="Actions"]')!;
    const tasks = document.querySelector("[data-task]")!;
    expect(rail().compareDocumentPosition(actions) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(actions.compareDocumentPosition(tasks) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("lists no command line for a task", async () => {
    await stepsAt(observer, 1440, {}, "?step=output");
    expect(document.querySelector('[data-task] code')).toBeNull();
    expect(text()).not.toContain("draft dossier stamp");
  });

  it("runs each read and shows what the core answered", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=check");
    button("Status").click();
    await settle();
    expect(calls(fetcher, "steps=true")).toBe(2);
    button("Gate").click();
    await settle();
    expect(document.querySelector('[role="dialog"]')?.textContent).toContain(`${DRAFT}: OK, 4 citations.`);
    button("Synthesis").click();
    await settle();
    expect(document.querySelector('[role="dialog"]')?.textContent).toContain("Line 7: single_key_run");
    expect(useConsoleStore().entries.map((entry) => entry.command ?? entry.title)).toEqual([`chitragupta draft dossier status ${DRAFT} --steps`, "c", "c"]);
    expect(useConsoleStore().entries[1]!.text).toContain("Files:");
    button("Show agenda").click();
    await settle();
    const dialog = [...document.querySelectorAll('[role="dialog"]')].at(-1)!;
    expect(dialog.textContent).toContain("A missing citekey");
    expect(dialog.textContent).toContain(`missing-citekey · 1. One · ${KEY}`);
    const accept = button("Accept finding: A prose finding");
    expect(accept.getAttribute("aria-disabled")).toBeNull();
  });

  it("checks the outline from the Outline step, and says a refusal", async () => {
    await stepsAt(observer, 1440, { outline: 404 }, "?step=outline");
    expect(document.querySelector('[data-pane="corpus"]')).toBeNull();
    button("Check outline").click();
    await settle();
    expect(document.querySelector('[role="dialog"]')?.textContent).toContain("could not load (404: boom)");
    unmountAll();
    observer = stubLanding();
    await stepsAt(observer, 1440, {}, "?step=outline");
    button("Check outline").click();
    await settle();
    expect(document.querySelector('[role="dialog"]')?.textContent).toContain("One: no queries");
  });

  it("draws every write of a stage ready", async () => {
    await stepsAt(observer, 1440, {}, "?step=output");
    for (const name of ["Snapshot", "Render", "Redline", "Evidence"]) expect(button(name).getAttribute("aria-disabled")).toBeNull();
    expectNoNumberedReference();
  });

  it("hands the draft to the agent from the toolbar, says a refusal, and offers its menu once bound", async () => {
    const { fetcher } = await stepsAt(observer, 1440, { scope: { status: 409, body: { detail: "This draft is open for writing in another tab" } } });
    useAgentStore().$patch({ session: { ...SESSION } });
    await nextTick();
    button("Hand to agent").click();
    await settle();
    expect(calls(fetcher, "/api/agent/scope")).toBe(1);
    expect(text()).toContain("another tab");
    useAgentStore().$patch({ session: { ...SESSION, binding: { draft: DRAFT, new: false, snapshot: null, gate: "unchecked" } } });
    await nextTick();
    expect(button("Hand to agent")).toBeUndefined();
    expect(document.querySelector("[data-agent-menu]")).not.toBeNull();
  });

  it("refreshes on each gate the agent runs on this draft, and not on another's", async () => {
    const { fetcher } = await stepsAt(observer);
    const agent = useAgentStore();
    const gate = { kind: "gate", seq: 3, agent: null, draft: DRAFT, trigger: "call", call: null, verdict: 0, ok: true, files: [], problem: null, notes: [] };
    agent.items.push({ kind: "gate", key: 3, agent: null, gate } as never);
    await settle();
    expect(calls(fetcher, "steps=true")).toBe(2);
    agent.items.push({ kind: "gate", key: 4, agent: null, gate: { ...gate, draft: "content/drafts/other.md" } } as never);
    agent.items.push({ kind: "prompt", key: 5, agent: null } as never);
    await settle();
    expect(calls(fetcher, "steps=true")).toBe(2);
  });
});

describe("the draft steps' states", () => {
  it.each([
    [{ steps: "never" }, "Loading the draft's steps…"],
    [{ steps: 500 }, "The list could not load (500: boom)."],
  ] as const)("says it is loading or why it failed", async (plan, said) => {
    await stepsAt(observer, 1440, plan);
    expect(text()).toContain(said);
  });

  it("keeps the steps loaded earlier while the server is not answering", async () => {
    const { fetcher } = await stepsAt(observer);
    fetcher.mockImplementation(() => Promise.reject(new TypeError("network")));
    button("Status").click();
    await settle();
    expect(text()).toContain("these steps were loaded earlier");
    expect(stages()).toHaveLength(6);
  });

  it("says the core's reason when the steps are not known", async () => {
    const entry = stepsEntry({ known: false, reason: "scope.md records no genre, so this draft's steps are not known.", stages: [], current: null, genre: null });
    await stepsAt(observer, 1440, { steps: stepsAnswer(entry) });
    expect(text()).toContain("scope.md records no genre");
    expect(text()).toContain("No genre recorded · steps");
    expect(document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent).toBe("Home▸No genre recorded▸Twins at a glance");
  });

  it("names a draft no longer on disk by its path", async () => {
    const entry = stepsEntry({ draft: null, title: null });
    await stepsAt(observer, 1440, { steps: stepsAnswer(entry) });
    expect(document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent).toBe(`Home▸Survey▸${DRAFT}`);
    expect(button("Hand to agent")).toBeDefined();
  });

  it("names the draft by its path until its steps load", async () => {
    await stepsAt(observer, 1440, { steps: "never" });
    expect(document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent).toBe(`Home▸${DRAFT}`);
  });

  it("sends a document with no dossier to the landing, which says why", async () => {
    const entry = stepsEntry({ known: false, reason: "No dossier for this draft.", dossier_missing: true, stages: [], current: null, genre: null });
    const { router } = await stepsAt(observer, 1440, { steps: stepsAnswer(entry) });
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe("/"));
    await settle();
    expect(useShellStore().landingNotice).toBe("survey.md is not a draft: it has no dossier. Start it from a card to create one.");
    expect(document.querySelector('[role="alert"]')?.textContent).toBe("survey.md is not a draft: it has no dossier. Start it from a card to create one.");
    expect(router.currentRoute.value.matched.length).toBe(1);
  });
});

describe("the draft workspace's modes", () => {
  it("opens in Read, remembers the draft, and switches Read and Edit with Ctrl+Shift+E", async () => {
    const { router } = await stepsAt(observer);
    expect(localStorage.getItem("chitragupta.lastDraft")).toBe(DRAFT);
    expect(document.querySelector("[data-document]")?.getAttribute("data-mode")).toBe("read");
    const press = () => window.dispatchEvent(new KeyboardEvent("keydown", { code: "KeyE", key: "E", ctrlKey: true, shiftKey: true, cancelable: true }));
    press();
    await settle();
    expect(router.currentRoute.value.query.mode).toBe("edit");
    press();
    await settle();
    expect(router.currentRoute.value.query.mode).toBeUndefined();
    window.dispatchEvent(new KeyboardEvent("keydown", { code: "Backquote", key: "~", ctrlKey: true, shiftKey: true, cancelable: true }));
    await settle();
    expect(router.currentRoute.value.query.mode).toBeUndefined();
  });

  it("keeps a step a link names in the new words, and a mode the link names", async () => {
    const { router } = await stepsAt(observer, 1440, {}, "?step=retrieval&mode=split");
    expect(router.currentRoute.value.query.step).toBe("retrieval");
    expect(document.querySelector("[data-document]")?.getAttribute("data-mode")).toBe("split");
    expect([...document.querySelectorAll('[data-pane="rail"] h3')].at(-1)?.textContent).toContain("Evidence");
  });
});
