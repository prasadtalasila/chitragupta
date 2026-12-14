import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as steps from "@/api/steps";
import AppShell from "@/shell/AppShell.vue";
import { useConsoleStore } from "@/stores/console";
import { useLayoutStore } from "@/stores/layout";

import { BOOK, bookServer, type BookPlan, pipeline, UNIT_DRAFT } from "./book-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { button, expectNoNumberedReference, settle, stubLanding, tab, text } from "./landing-dom";
import { stepsAnswer, stepsEntry } from "./steps-data";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

async function bookAt(width = 1440, plan: BookPlan = {}, query = "") {
  const fetcher = bookServer(plan);
  const mounted = await mountWithApp(AppShell, {}, `/book/${BOOK}${query}`);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  for (let round = 0; round < 3; round++) {
    await vi.dynamicImportSettled();
    await settle();
  }
  return { ...mounted, fetcher };
}

function subway(): string[] {
  return [...document.querySelectorAll('nav[aria-label="Book pipeline"] a')].map((found) => found.textContent!.replace(/\s+/g, " ").trim());
}

function link(name: string): HTMLAnchorElement {
  return [...document.querySelectorAll<HTMLAnchorElement>('nav[aria-label="Book pipeline"] a')].find((found) => found.textContent!.includes(name))!;
}

function dialogText(): string {
  return [...document.querySelectorAll('[role="dialog"]')].at(-1)?.textContent ?? "";
}

describe("the book at 1440px", () => {
  it("draws the five stops and each chapter as the pipeline says, the current one marked", async () => {
    await bookAt();
    expect(subway()).toEqual([
      "●Spec, done",
      "!Sign-off 1, changed since sign-off",
      "○Chapters, pending",
      "○Chapter 1, Vocabulary, unwritten",
      "●Chapter 2, Staleness, accepted",
      "○Assemble, blocked",
      "◌Sign-off 2, not recorded",
    ]);
    expect(link("Sign-off 1").getAttribute("aria-current")).toBe("step");
    expect(document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent).toBe("Digital Twin Basics · Book");
    expect(text()).toContain("Chapters changed: ch-staleness");
    expect(text()).toContain("No longer in the outline: ch-old");
    expect(button("Sign the outline").getAttribute("aria-disabled")).toBeNull();
    expectNoNumberedReference();
  });

  it("shows each stop's panel, and moves along the subway by key", async () => {
    const { router } = await bookAt();
    for (const [stop, said] of [
      ["spec", "2 part, 2 chapter"],
      ["chapters", "Staleness: accepted · agrees"],
      ["assemble", "Waits for a signed outline"],
      ["signoff_2", "Not recorded."],
    ] as const) {
      await router.replace({ path: `/book/${BOOK}`, query: { stop } });
      await settle();
      expect(text()).toContain(said);
    }
    link("Spec").focus();
    link("Spec").dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
    expect(document.activeElement).toBe(link("Sign-off 1"));
    link("Sign-off 1").dispatchEvent(new KeyboardEvent("keydown", { key: "q", bubbles: true }));
    expect(document.activeElement).toBe(link("Sign-off 1"));
  });

  it("shows a chapter's checks from its draft's steps, and opens it through the bind dialog", async () => {
    const { fetcher, router } = await bookAt(1440, {}, "?stop=chapters&unit=ch-staleness");
    expect(text()).not.toContain(UNIT_DRAFT);
    expect(text()).toContain("Gate: FAIL");
    expect(text()).toContain("Agenda: 2 open");
    expect(text()).toContain("Draft: current");
    expect(button("Accept chapter").getAttribute("aria-disabled")).toBeNull();
    await import("@/screens/DraftWorkspace.vue");
    button("Open chapter ▸").click();
    await settle();
    button("Read").click();
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe("/drafts/twin-basics/ch-staleness"));
    expect(fetcher.mock.calls.filter(([path]) => path === "/api/agent/scope")).toHaveLength(0);
  });

  it("runs the book's reads and shows what the core answered", async () => {
    const { fetcher, router } = await bookAt(1440, {}, "?stop=signoff_1");
    button("Spec status").click();
    await settle();
    expect(dialogText()).toContain("State: changed");
    button("Show outline").click();
    await settle();
    expect(dialogText()).toContain("  Vocabulary [ch-vocabulary]");
    const before = fetcher.mock.calls.filter(([path]) => String(path).includes("pipeline=true")).length;
    button("Status").click();
    await settle();
    expect(fetcher.mock.calls.filter(([path]) => String(path).includes("pipeline=true")).length).toBe(before + 1);
    await router.replace({ path: `/book/${BOOK}`, query: { stop: "chapters", unit: "ch-staleness" } });
    await settle();
    button("Gate").click();
    await settle();
    expect(dialogText()).toContain("OK, 4 citations.");
    button("Status").click();
    await settle();
    expect(fetcher.mock.calls.filter(([path]) => String(path).includes("steps=true")).length).toBe(2);
    button("Show agenda").click();
    await settle();
    expect(dialogText()).toContain("A missing citekey");
    expect(useConsoleStore().entries.map((entry) => entry.failed)).toEqual([false, false, false, false, false, false]);
  });

  it.each(["assembled", "stale"] as const)("gates the book's book.tex from an Assemble stop that is %s", async (state) => {
    const stops = pipeline().stops.map((found) => (found.id === "assemble" ? { ...found, state, detail: "content/rendered/twin-basics/book.tex is newer than every unit." } : found));
    const { fetcher } = await bookAt(1440, { pipeline: pipeline({ stops }) }, "?stop=assemble");
    expect(button("Gate").getAttribute("aria-disabled")).toBeNull();
    button("Gate").click();
    await settle();
    expect(dialogText()).toContain("OK, 4 citations.");
    expect(fetcher).toHaveBeenCalledWith(`/api/draft/gate?${new URLSearchParams({ book: BOOK })}`, expect.anything());
  });

  it.each(["blocked", "ready"] as const)("draws Gate disabled on an Assemble stop that is %s", async (state) => {
    const stops = pipeline().stops.map((found) => (found.id === "assemble" ? { ...found, state } : found));
    const { fetcher } = await bookAt(1440, { pipeline: pipeline({ stops }) }, "?stop=assemble");
    expect(button("Gate").getAttribute("aria-disabled")).toBe("true");
    expect(document.getElementById(button("Gate").getAttribute("aria-describedby")!)?.textContent).toBe("Not yet available in the webapp");
    button("Gate").click();
    await settle();
    expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/gate"))).toHaveLength(0);
    expectNoNumberedReference();
  });

  it("says a filled-in stage that has not run is filled in, not pending", async () => {
    const filled = stepsEntry({ stages: stepsEntry().stages.map((found) => (found.id === "outline" ? { ...found, state: "pending" as const, filled: true } : found)) });
    vi.spyOn(steps, "getSteps").mockResolvedValue(stepsAnswer(filled));
    await bookAt(1440, {}, "?stop=chapters&unit=ch-vocabulary");
    expect(text()).toContain("Outline: filled in, not run yet");
  });

  it("says why a chapter's steps are not known, and an unknown gate", async () => {
    const unknown = stepsEntry({ known: false, reason: "No dossier for this draft.", stages: [], current: null, gate: null, gate_problem: "No ledger.", agenda: null });
    vi.spyOn(steps, "getSteps").mockResolvedValue(stepsAnswer(unknown));
    await bookAt(1440, {}, "?stop=chapters&unit=ch-vocabulary");
    expect(text()).toContain("Vocabulary (unwritten)");
    expect(text()).toContain("No dossier for this draft.");
    expect(text()).toContain("Gate: unknown");
  });
});

describe("the book's states and tiers", () => {
  it.each([
    ["never", "Loading the book's pipeline…"],
    [500, "The list could not load (500: boom)."],
  ] as const)("says it is loading or why it failed", async (answered, said) => {
    await bookAt(1440, { pipeline: answered });
    expect(text()).toContain(said);
  });

  it("keeps the pipeline loaded earlier while the server is not answering", async () => {
    const { fetcher } = await bookAt();
    fetcher.mockImplementation(() => Promise.reject(new TypeError("network")));
    button("Status").click();
    await settle();
    expect(text()).toContain("this pipeline was loaded earlier");
  });

  it("draws an outline that does not parse as a stop with its problems", async () => {
    const broken = pipeline({ title: null, spec: null, units: null, current: "spec", stops: [{ id: "spec", label: "Spec", state: "problems", detail: "[spec] a problem" }, ...pipeline().stops.slice(1)] });
    await bookAt(1440, { pipeline: broken });
    expect(text()).toContain("[spec] a problem");
    expect(subway()).toHaveLength(5);
    expect(document.querySelector('nav[aria-label="Breadcrumb"]')?.textContent).toBe(`${BOOK} · Book`);
  });

  it("draws no chapter dots for an outline that does not parse at 1024px", async () => {
    await bookAt(1024, { pipeline: pipeline({ title: null, spec: null, units: null }) });
    expect(document.querySelectorAll('nav[aria-label="Book pipeline, dots"] button')).toHaveLength(5);
  });

  it("draws the stops and a dot per chapter at 1024px, each named in full", async () => {
    const { router } = await bookAt(1024);
    expect(useLayoutStore().tier).toBe("medium");
    const dots = [...document.querySelectorAll('nav[aria-label="Book pipeline, dots"] button')];
    expect(dots.map((found) => found.getAttribute("aria-label"))).toEqual([
      "Spec, done",
      "Sign-off 1, changed since sign-off",
      "Chapters, pending",
      "Chapter 1, Vocabulary, unwritten",
      "Chapter 2, Staleness, accepted",
      "Assemble, blocked",
      "Sign-off 2, not recorded",
    ]);
    button("Chapter 2, Staleness, accepted").click();
    await settle();
    expect(router.currentRoute.value.query).toMatchObject({ stop: "chapters", unit: "ch-staleness" });
    button("Assemble, blocked").click();
    await settle();
    expect(router.currentRoute.value.query.stop).toBe("assemble");
  });

  it("is the Book tab at 375px, a choice opening its panel in a bottom sheet that Esc closes", async () => {
    await bookAt(375);
    expect([...document.querySelectorAll('[role="tab"]')].map((found) => found.textContent?.trim())).toEqual(["Book", "Agent"]);
    expect(tab("Book").getAttribute("aria-selected")).toBe("true");
    link("Assemble").click();
    await settle();
    expect(dialogText()).toContain("Waits for a signed outline");
    document.activeElement?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    link("Chapter 2").click();
    await settle();
    expect(dialogText()).toContain("Open chapter");
    button("Gate").click();
    await settle();
    expect(text()).toContain("OK, 4 citations.");
  });

  it("runs a stop's read from its bottom sheet at 375px", async () => {
    const { fetcher } = await bookAt(375);
    link("Spec").click();
    await settle();
    button("Status").click();
    await settle();
    expect(fetcher.mock.calls.filter(([path]) => String(path).includes("pipeline=true"))).toHaveLength(2);
  });

  it("says a passing gate, and closes the agenda and a read's sheet on Esc", async () => {
    const passing = stepsEntry({ gate: { path: UNIT_DRAFT, ok: true, citations: 1, unknown: [], outside: null } });
    vi.spyOn(steps, "getSteps").mockResolvedValue(stepsAnswer(passing));
    await bookAt(1440, {}, "?stop=chapters&unit=ch-staleness");
    expect(text()).toContain("Gate: OK");
    for (const name of ["Show agenda", "Gate"]) {
      button(name).click();
      await settle();
      document.activeElement?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      await settle();
      document.activeElement?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      await settle();
      expect(document.querySelector('[role="dialog"]')).toBeNull();
    }
  });

  it("asks the pipeline once while a read is in flight", async () => {
    const { fetcher } = await bookAt();
    button("Status").click();
    button("Status").click();
    await settle();
    expect(fetcher.mock.calls.filter(([path]) => String(path).includes("pipeline=true"))).toHaveLength(2);
  });

  it("opens no sheet for a stop the pipeline does not hold at 375px", async () => {
    const { router } = await bookAt(375);
    await router.replace({ path: `/book/${BOOK}`, query: { stop: "nowhere" } });
    await settle();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it("shows no agenda while a chapter's steps load", async () => {
    vi.spyOn(steps, "getSteps").mockReturnValue(new Promise(() => undefined));
    await bookAt(1440, {}, "?stop=chapters&unit=ch-staleness");
    button("Show agenda").click();
    await settle();
    expect(dialogText()).toContain("No agenda filed for this draft.");
  });
});
