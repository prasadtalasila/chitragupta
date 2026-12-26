import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import { useAgentStore } from "@/stores/agent";
import { useConsoleStore } from "@/stores/console";
import { useShellStore } from "@/stores/shell";
import { useStepsStore } from "@/stores/steps";

import { SESSION } from "./agent-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { button, expectNoNumberedReference, settle, stubLanding, text } from "./landing-dom";
import { DRAFT, stepsAnswer, stepsEntry } from "./steps-data";
import { calls, menu, stepButton, stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const GUIDED = [
  "Prepare: ✓Scope, done: –Outline, not used",
  "Draft: –Skeleton, not used: ○Content, pending: References: Render",
  "Review: Style: Text overlap: ✓Report, done",
  "Cost: Tokens",
  "Backup: Snapshot: Versions: Roll back: Restore: Reviewer copy",
];

describe("the step menu at 1440px", () => {
  it("draws the guided steps in their groups with the payload's marks, the open one current", async () => {
    await stepsAt(observer);
    expect(menu()).toEqual(GUIDED);
    expect(stepButton("content").getAttribute("aria-current")).toBe("page");
    expect(stepButton("scope").getAttribute("aria-current")).toBeNull();
    expect(stepButton("scope").querySelector(".ms-auto")?.classList.contains("sr-only")).toBe(true);
    expect(stepButton("content").querySelector(".ms-auto")?.classList.contains("sr-only")).toBe(false);
    expect(button("Guided").getAttribute("aria-pressed")).toBe("true");
    expect(button("+ Add a step")).toBeUndefined();
    expect(document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent).toBe("Survey▸Twins at a glance");
    expect(document.querySelector('nav[aria-label="Breadcrumb"] li:nth-child(1) a')?.getAttribute("href")).toBe("#/?genre=survey");
    expect(document.querySelector('[data-pane="step"] [data-screen-heading]')?.textContent).toBe("Twins at a glance");
    expectNoNumberedReference();
  });

  it("opens a step on a click and moves along the menu by key", async () => {
    const { router } = await stepsAt(observer);
    stepButton("report").click();
    await settle();
    expect(router.currentRoute.value.query.step).toBe("report");
    expect(document.querySelector('[data-pane="step"] [data-screen-heading]')?.textContent).toBe("Report · Twins at a glance");
    stepButton("scope").focus();
    stepButton("scope").dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
    expect(document.activeElement).toBe(stepButton("outline"));
    stepButton("outline").dispatchEvent(new KeyboardEvent("keydown", { key: "End", bubbles: true }));
    expect(document.activeElement).toBe(stepButton("reviewer-copy"));
    stepButton("reviewer-copy").dispatchEvent(new KeyboardEvent("keydown", { key: "x", bubbles: true }));
    expect(document.activeElement).toBe(stepButton("reviewer-copy"));
  });

  it("starts at the step an old link names, as the step it became, and binds nothing on arriving", async () => {
    const { fetcher, router } = await stepsAt(observer, 1440, {}, "?step=check");
    expect(router.currentRoute.value.query.step).toBe("report");
    expect(text()).toContain("Filed 2026-12-01T10:00:00. The draft changed after this agenda was filed.");
    expect(text()).toContain("A missing citekey");
    expect(calls(fetcher, "/api/agent/scope")).toBe(0);
  });

  it("shows a step the link names though it is not ticked, and adds it", async () => {
    await stepsAt(observer, 1440, {}, "?step=brief");
    expect(menu().at(-1)).toBe("Dossier: Brief");
    expect(document.querySelector("[data-not-ticked]")?.textContent).toContain("Not in your steps");
    button("Add Brief to your steps").click();
    await settle();
    expect(document.querySelector("[data-not-ticked]")).toBeNull();
    expect(JSON.parse(localStorage.getItem(`chitragupta.steps.${DRAFT}`)!)).toContain("brief");
    expect(menu().at(-1)).toBe("Dossier: Brief");
  });

  it("reads another draft's own ticks when the workspace moves to it", async () => {
    localStorage.setItem("chitragupta.steps.content/drafts/dt-overview/other.md", '["brief"]');
    const { router } = await stepsAt(observer);
    await router.replace("/drafts/dt-overview/other");
    await settle();
    expect(menu()).toEqual(["Draft: ○Content, pending", "Dossier: Brief"]);
  });

  it("falls back to the draft for a step no catalogue names", async () => {
    await stepsAt(observer, 1440, {}, "?step=nothing");
    expect(stepButton("content").getAttribute("aria-current")).toBe("page");
  });
});

describe("a step's view", () => {
  it("opens a dossier file in Read with the toolbar, and the draft for Content", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=scope");
    expect(calls(fetcher, "/api/draft/dossier/file?name=scope.md") + calls(fetcher, "name=scope.md")).toBeGreaterThan(0);
    expect(document.querySelector("[data-step-view]")?.getAttribute("data-step-view")).toBe("document");
    expect(document.querySelector('[role="toolbar"][aria-label="Draft"]')).not.toBeNull();
    expect(document.querySelector("[data-run-form]")).toBeNull();
  });

  it("runs a read from its form and prints it to the console", async () => {
    await stepsAt(observer, 1440, {}, "?step=style");
    expect([...document.querySelectorAll("[data-run]")].map((found) => found.getAttribute("data-run"))).toEqual([
      "GET /api/draft/style",
      "POST /api/draft/style/fix",
      "POST /api/draft/style/dismiss",
      "POST /api/draft/style/restore",
    ]);
    (document.querySelector('[data-run="GET /api/draft/style"]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector('[data-run-form] [data-field="language"]')).not.toBeNull());
    expect(document.querySelector('[data-field="drafts"]')).toBeNull();
    (document.querySelector("[data-run-form] form button[type=submit]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(useConsoleStore().last?.command).toBe("c"));
  });

  it("files the agenda again and rechecks it against the filed one, and has no recheck before one is filed", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=report");
    expect([...document.querySelectorAll("[data-run]")].map((found) => found.textContent)).toEqual(["Show the agenda", "Rerun the agenda", "Recheck the agenda"]);
    (document.querySelector('[data-run="POST /api/review/agenda/baseline"]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(calls(fetcher, "/api/review/agenda/baseline")).toBe(1));
    const [, init] = fetcher.mock.calls.find(([path]) => path === "/api/review/agenda/baseline")! as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ draft: DRAFT, baseline: "content/review/dt-overview/survey.agenda.json" });
    await vi.waitFor(() => expect(document.querySelector("[data-run-file] pre")?.textContent).toBe("# Agenda\n"));
    expect(calls(fetcher, "steps=true")).toBe(2);
    unmountAll();
    observer = stubLanding();
    await stepsAt(observer, 1440, { steps: stepsAnswer(stepsEntry({ agenda: null })) }, "?step=report");
    expect([...document.querySelectorAll("[data-run]")].map((found) => found.textContent)).toEqual(["Show the agenda", "Rerun the agenda"]);
    expect(text()).toContain("No agenda filed for this draft.");
    unmountAll();
    observer = stubLanding();
    const fresh = stepsEntry();
    await stepsAt(observer, 1440, { steps: stepsAnswer({ ...fresh, agenda: { ...fresh.agenda!, older_than_draft: false } }) }, "?step=report");
    expect(text()).toContain("Filed 2026-12-01T10:00:00.");
    expect(text()).not.toContain("The draft changed after");
  });

  it("accepts a finding from the agenda through its confirmation and reads the steps again", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=report");
    const before = calls(fetcher, "steps=true");
    (document.querySelector('[aria-label^="Accept finding: "]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-write] [data-confirm-go]:not([disabled])")).toBeTruthy());
    (document.querySelector("[data-confirm-go]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
  });

  it("splits Outline into a paper and the outline, and keeps Retrieval's log writes in a row of their own", async () => {
    await stepsAt(observer, 1440, {}, "?step=outline");
    expect(document.querySelector("[data-step-view]")?.getAttribute("data-step-view")).toBe("outline");
    expect(document.querySelector("[data-paper-chooser]")).not.toBeNull();
    expect(document.querySelector("[data-outline]")).not.toBeNull();
    expect(document.querySelector("[data-retrieval-logs]")).toBeNull();
    unmountAll();
    await stepsAt(observer, 1440, {}, "?step=retrieval");
    expect(document.querySelector("[data-retrieval]")).not.toBeNull();
    expect([...document.querySelectorAll("[data-retrieval-logs] [data-run]")].map((found) => found.getAttribute("data-run"))).toEqual([
      "POST /api/draft/retrieve/search/log",
      "POST /api/draft/retrieve/evidence/log",
    ]);
  });
});

describe("the workspace", () => {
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
    expect(menu()).toHaveLength(5);
  });

  it("keeps the steps loaded earlier while the server is not answering", async () => {
    const { fetcher } = await stepsAt(observer);
    fetcher.mockImplementation(() => Promise.reject(new TypeError("network")));
    await useStepsStore().refresh(DRAFT, true);
    await settle();
    expect(text()).toContain("these steps were loaded earlier");
    expect(menu()).toEqual(GUIDED);
  });

  it("says the core's reason when the steps are not known, and marks nothing", async () => {
    const entry = stepsEntry({ known: false, reason: "scope.md records no genre, so this draft's steps are not known.", stages: [], current: null, genre: null });
    await stepsAt(observer, 1440, { steps: stepsAnswer(entry) });
    expect(text()).toContain("scope.md records no genre");
    expect(menu()[0]).toBe("Prepare: Scope: Outline");
    expect(document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent).toBe("No genre recorded▸Twins at a glance");
    expect(document.querySelector('nav[aria-label="Breadcrumb"] li:nth-child(2) a')).toBeNull();
  });

  it("names a draft no longer on disk by its path", async () => {
    const entry = stepsEntry({ draft: null, title: null });
    await stepsAt(observer, 1440, { steps: stepsAnswer(entry) });
    expect(document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent).toBe(`Survey▸${DRAFT}`);
    expect(button("Hand to agent")).toBeDefined();
  });

  it("names the draft by its path until its steps load", async () => {
    await stepsAt(observer, 1440, { steps: "never" });
    expect(document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent).toBe(`${DRAFT}`);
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
    const { router } = await stepsAt(observer, 1440, {}, "?step=sections&mode=split");
    expect(router.currentRoute.value.query.step).toBe("sections");
    expect(document.querySelector("[data-document]")?.getAttribute("data-mode")).toBe("split");
    expect(stepButton("sections").getAttribute("aria-current")).toBe("page");
    expect([...document.querySelectorAll("[data-run]")].map((found) => found.textContent)).toEqual(["Sections", "Write sections.md"]);
  });
});
