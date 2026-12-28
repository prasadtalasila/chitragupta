import { describe, expect, it, vi } from "vitest";

import { useConsoleStore } from "@/stores/console";

import { BOOK, nextOf, tablePipeline, withNext } from "./book-data";
import { cells, chaptersAt, draft, more, press, restart, result, row, tick, useChaptersScreen } from "./book-chapters-dom";
import { button, expectNoNumberedReference, settle, text } from "./landing-dom";

useChaptersScreen();

describe("the chapters table", () => {
  it("draws the chapters by part, each with its state, gate, agenda and one button, and no path", async () => {
    await chaptersAt();
    expect([...document.querySelectorAll("[data-part]")].map((part) => part.getAttribute("data-part"))).toEqual(["part-what", "part-honest", "appendices", "front"]);
    expect(cells("ch-vocabulary")).toEqual(["", "1", "Vocabulary", "drafted, not accepted", "OK", "2", "Accept", ""]);
    expect(cells("ch-staleness").slice(3)).toEqual(["changed since accepted", "OK", "2", "Re-accept", ""]);
    expect(cells("ch-sync").slice(3)).toEqual(["accepted", "OK", "–", "Open", ""]);
    expect(cells("ch-drift")).toEqual(["", "4", "Drift", "not written yet", "–", "–", "Write…", ""]);
    expect(cells("ch-math").slice(1, 2)).toEqual(["A"]);
    expect(cells("ch-math").slice(4, 5)).toEqual(["FAIL"]);
    expect(text()).toContain("Part I: What a Twin Is 2 chapters · 0 accepted");
    expect(text()).not.toContain("content/drafts");
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    expect(row("ch-vocabulary").querySelector("a")?.getAttribute("href")).toBe("#/drafts/twin-basics/ch-vocabulary");
    expect(row("ch-drift").querySelector("a")).toBeNull();
    expectNoNumberedReference();
  });

  it("names the next step, and the filters cut the table to what needs action", async () => {
    await chaptersAt();
    expect(document.querySelector("[data-next]")?.textContent).toContain("Next: the core's own words on Vocabulary.");
    expect([...document.querySelectorAll("[data-filter]")].map((found) => found.textContent!.trim())).toEqual(["All 6", "Needs action 4", "Stale 1", "Accepted 2"]);
    press(document, '[data-filter="stale"]');
    await settle();
    expect([...document.querySelectorAll("[data-chapter]")].map((found) => found.getAttribute("data-chapter"))).toEqual(["ch-staleness"]);
    expect(document.querySelector('[data-filter="stale"]')?.getAttribute("aria-pressed")).toBe("true");
    press(document, '[data-filter="accepted"]');
    await settle();
    expect(document.querySelectorAll("[data-part]")).toHaveLength(2);
  });

  it("opens the next chapter in the overlay, or asks the agent to write it when it is not written", async () => {
    await chaptersAt();
    expect(document.querySelector("[data-next-go]")!.textContent!.trim()).toBe("Review chapter 1 ▸");
    press(document, "[data-next-go]");
    await vi.waitFor(() => expect(document.querySelector("[data-chapter-overlay]")).not.toBeNull(), { timeout: 5000 });
    restart();
    await chaptersAt({ pipeline: tablePipeline(["ch-drift"]) });
    expect(button("Write chapter 4…")).toBeDefined();
  });

  it("names no number for a chapter that has none", async () => {
    const next = nextOf("chapter", "start.", "chapters", { chapter: "ch-intro" });
    await chaptersAt({ pipeline: withNext(tablePipeline(), "chapters", next) });
    expect(document.querySelector("[data-next-go]")!.textContent!.trim()).toBe("Review ▸");
    restart();
    const unwritten = tablePipeline(["ch-intro"]);
    unwritten.units!.chapters[0]!.state = "unwritten";
    await chaptersAt({ pipeline: withNext(unwritten, "chapters", next) });
    expect(document.querySelector("[data-next-go]")!.textContent!.trim()).toBe("Write…");
  });

  it.each(["sign-first", "no-chapters"] as const)("sends %s to the Outline stage", async (rule) => {
    await chaptersAt({ pipeline: withNext(tablePipeline(), "chapters", nextOf(rule, "the outline first.", "outline")) });
    const link = document.querySelector("[data-next] a")!;
    expect([link.textContent!.trim(), link.getAttribute("href")]).toEqual(["Outline ▸", `#/book/${BOOK}?stop=outline`]);
  });

  it("points to Assemble once every chapter is accepted", async () => {
    await chaptersAt({ pipeline: tablePipeline(["ch-sync", "ch-intro"]) });
    expect(document.querySelector("[data-next]")?.textContent).toContain("every chapter is accepted");
    expect(document.querySelector("[data-next] a")?.getAttribute("href")).toBe(`#/book/${BOOK}?stop=assemble`);
  });

  it("links the book bar to the Outline stage", async () => {
    await chaptersAt();
    const link = [...document.querySelectorAll("a")].find((found) => found.textContent?.trim() === "Outline ▸")!;
    expect(link.getAttribute("href")).toBe(`#/book/${BOOK}?stop=outline`);
  });

  it("marks the chapter a link names in the query", async () => {
    await chaptersAt({}, "?stop=chapters&unit=ch-sync");
    expect(row("ch-sync").getAttribute("aria-current")).toBe("true");
    expect(row("ch-sync").className).toContain("bg-accent");
  });
});

describe("the chapters' reads", () => {
  it("gates every written chapter from the book bar and prints the lines in the paper, relative to the book", async () => {
    const { fetcher } = await chaptersAt();
    press(document, "[data-book-gate]");
    await vi.waitFor(() => expect(result()).toContain("Citations: all chapters"));
    expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/gate"))).toHaveLength(5);
    expect(result()).toContain("OK, 4 citations.");
    expect(result()).not.toContain("content/drafts");
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    expect(useConsoleStore().entries.length).toBeGreaterThan(0);
  });

  it("reads a chapter's steps again after a finding is accepted from its agenda", async () => {
    const { fetcher } = await chaptersAt();
    press(document, "[data-book-agenda]");
    await vi.waitFor(() => expect(document.querySelectorAll('[aria-label^="Accept finding: "]').length).toBeGreaterThan(0));
    const before = fetcher.mock.calls.filter(([path]) => String(path).includes("steps=true")).length;
    (document.querySelector('[aria-label^="Accept finding: "]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect((document.querySelector("[data-confirm-write] [data-confirm-go]") as HTMLButtonElement | null)?.disabled).toBe(false));
    (document.querySelector("[data-confirm-write] [data-confirm-go]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(fetcher.mock.calls.filter(([path]) => String(path).includes("steps=true")).length).toBe(before + 1));
  });

  it("gates a part, and the selected chapters", async () => {
    const { fetcher } = await chaptersAt();
    press(document.querySelector('[data-part="part-what"]')!, "[data-part-gate]");
    await vi.waitFor(() => expect(result()).toContain("Citations: Part I: What a Twin Is"));
    expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/gate"))).toHaveLength(2);
    tick("ch-sync");
    await settle();
    press(document, "[data-bulk-gate]");
    await vi.waitFor(() => expect(result()).toContain("Citations: selected chapters"));
    expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/gate"))).toHaveLength(3);
  });

  it("shows every chapter's agenda with its Accept finding, and a word when nothing is written", async () => {
    await chaptersAt();
    press(document, "[data-book-agenda]");
    await vi.waitFor(() => expect(document.querySelectorAll('[aria-label^="Accept finding: "]').length).toBeGreaterThan(0));
    expect(result()).toContain("Agenda: all chapters");
    expect(result()).toContain("No agenda filed for this draft.");
    tick("ch-staleness");
    await settle();
    press(document, "[data-bulk-agenda]");
    await vi.waitFor(() => expect(result()).toContain("Agenda: selected chapters"));
    restart();
    await chaptersAt({ pipeline: tablePipeline(["ch-drift"]) });
    press(document, "[data-book-agenda]");
    await vi.waitFor(() => expect(result()).toContain("No chapter is written yet."));
  });

  it("says a read's refusal in the paper, relative to the book", async () => {
    await chaptersAt({ contract: 500 });
    await more("ch-vocabulary", "contract");
    await vi.waitFor(() => expect(document.querySelector("[data-book-result] [role=alert]")?.textContent).toContain("The list could not load (500: boom)."));
  });
});

describe("the row menu", () => {
  it("prints the unit's contract in the paper, with no path", async () => {
    await chaptersAt();
    await more("ch-vocabulary", "contract");
    await vi.waitFor(() => expect(result()).toContain("Unit contract: 1 Vocabulary"));
    expect(result()).toContain("Draft: ch-vocabulary.md");
    expect(result()).toContain("Establish the three levels.");
    expect(result()).not.toContain("content/drafts");
  });

  it("runs the chapter's gate and agenda", async () => {
    const { fetcher } = await chaptersAt();
    await more("ch-vocabulary", "gate");
    await vi.waitFor(() => expect(result()).toContain("Citations: 1 Vocabulary"));
    expect(fetcher).toHaveBeenCalledWith(`/api/draft/gate?${new URLSearchParams({ draft: draft("ch-vocabulary") })}`, expect.anything());
    await more("ch-vocabulary", "agenda");
    await vi.waitFor(() => expect(result()).toContain("Agenda: 1 Vocabulary"));
  });

  it.each([
    ["edit", "/drafts/twin-basics/ch-vocabulary", { mode: "edit" }],
    ["changes", "/drafts/twin-basics/ch-vocabulary", { step: "versions", diff: "latest" }],
    ["render", "/drafts/twin-basics/ch-vocabulary", { step: "render" }],
    ["copy", "/drafts/twin-basics/ch-vocabulary", {}],
    ["dossier", "/drafts/twin-basics/ch-vocabulary/-/dossier", {}],
  ] as const)("opens the draft page for %s", async (item, path, query) => {
    const { router } = await chaptersAt();
    await import("@/screens/DraftWorkspace.vue");
    await import("@/screens/DossierScreen.vue");
    await more("ch-vocabulary", item);
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe(path));
    expect(router.currentRoute.value.query).toEqual(query);
  });

  it("offers an unwritten chapter only what needs no draft", async () => {
    await chaptersAt();
    press(row("ch-drift"), "[data-chapter-more]");
    await vi.waitFor(() => expect(document.querySelector("[data-item]")).not.toBeNull());
    expect([...document.querySelectorAll("[data-item]")].map((found) => found.getAttribute("data-item"))).toEqual(["contract", "dossier"]);
  });

  it("opens the rendered chapter in an overlay with the draft's Render view, and Esc closes it", async () => {
    await chaptersAt();
    await more("ch-vocabulary", "rendered");
    await vi.waitFor(() => expect(document.querySelector("[data-chapter-overlay] [data-render-view]")).not.toBeNull(), { timeout: 5000 });
    const overlay = document.querySelector("[data-chapter-overlay]")!;
    expect(overlay.textContent).toContain("1 Vocabulary");
    expect(overlay.textContent).toContain("Citations OK · Agenda 2 open");
    document.activeElement?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await vi.waitFor(() => expect(document.querySelector("[data-chapter-overlay]")).toBeNull());
  });
});

