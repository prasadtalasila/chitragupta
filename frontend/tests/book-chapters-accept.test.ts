import { describe, expect, it, vi } from "vitest";

import { useAgentStore } from "@/stores/agent";

import { acceptedMany, BOOK, tablePipeline } from "./book-data";
import { chaptersAt, confirmed, dialog, draft, more, posted, press, restart, result, row, tick, useChaptersScreen } from "./book-chapters-dom";
import { button, settle, text } from "./landing-dom";

useChaptersScreen();

describe("the overlay", () => {
  async function opened(id: string): Promise<void> {
    press(row(id), "[data-primary]");
    await settle();
    await vi.waitFor(() => expect(document.querySelector("[data-chapter-overlay]")).not.toBeNull(), { timeout: 5000 });
  }

  it("opens an accepted chapter from its one button, with no Accept in it and a dash for a chapter with no agenda", async () => {
    await chaptersAt();
    await opened("ch-sync");
    expect(document.querySelector("[data-overlay-accept]")).toBeNull();
    expect(document.querySelector("[data-chapter-overlay]")?.textContent).toContain("Citations OK · Agenda –");
  });

  it("takes the person to the draft", async () => {
    const { router } = await chaptersAt();
    await import("@/screens/DraftWorkspace.vue");
    await opened("ch-sync");
    press(document, "[data-overlay-draft]");
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe("/drafts/twin-basics/ch-sync"));
    expect(document.querySelector("[data-chapter-overlay]")).toBeNull();
  });

  it("shows the agenda in the paper and closes", async () => {
    await chaptersAt();
    await opened("ch-sync");
    press(document, "[data-overlay-agenda]");
    await vi.waitFor(() => expect(result()).toContain("Agenda: 3 Synchronisation"));
    expect(document.querySelector("[data-chapter-overlay]")).toBeNull();
  });

  it("accepts a stale chapter through the same dialog as its row's button", async () => {
    const fetcher = (await chaptersAt()).fetcher;
    await more("ch-staleness", "rendered");
    await vi.waitFor(() => expect(document.querySelector("[data-overlay-accept]")).not.toBeNull(), { timeout: 5000 });
    press(document, "[data-overlay-accept]");
    await vi.waitFor(() => expect(dialog()).not.toBeNull(), { timeout: 5000 });
    expect(document.querySelector("[data-chapter-overlay]")).toBeNull();
    await confirmed();
    await vi.waitFor(() => expect(posted(fetcher, "/api/draft/unit/accept")).toHaveLength(1), { timeout: 5000 });
  });
});

describe("accepting several chapters", () => {
  it("asks once for the selected chapters that can be accepted, and shows each unit's outcome in the paper", async () => {
    const many = acceptedMany([{ unit: "ch-vocabulary" }, { unit: "ch-staleness", reason: "the citation gate refuses content/drafts/twin-basics/ch-staleness.md, so it cannot be accepted." }]);
    const { fetcher } = await chaptersAt({ many });
    tick("ch-vocabulary");
    tick("ch-staleness");
    tick("ch-sync");
    tick("ch-drift");
    await settle();
    expect(text()).toContain("4 selected");
    expect(button("Accept selected (2)")).toBeDefined();
    press(document, "[data-bulk-accept]");
    await vi.waitFor(() => expect(dialog()?.textContent).toContain("Accept 2"), { timeout: 5000 });
    expect(posted(fetcher, "/api/confirm")).toEqual([{ route: "/api/draft/unit/accept-many", body: { book: BOOK, units: ["ch-vocabulary", "ch-staleness"] } }]);
    expect(dialog().querySelector('input[type="checkbox"]')).toBeNull();
    await confirmed();
    await vi.waitFor(() => expect(result()).toContain("Accepted 1 of 2."), { timeout: 5000 });
    expect(posted(fetcher, "/api/draft/unit/accept-many")).toEqual([{ book: BOOK, units: ["ch-vocabulary", "ch-staleness"], expect: "e".repeat(64) }]);
    expect(result()).toContain("✔ 1 Vocabulary accepted at digest d-ch-vocabulary.");
    expect(result()).toContain("✗ 2 Staleness refused: the citation gate refuses ch-staleness.md, so it cannot be accepted.");
    expect(result()).not.toContain("content/drafts");
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it("offers the refused chapter's page and its gate result", async () => {
    const many = acceptedMany([{ unit: "ch-staleness", reason: "refused" }]);
    const { fetcher, router } = await chaptersAt({ many });
    await import("@/screens/DraftWorkspace.vue");
    tick("ch-staleness");
    await settle();
    press(document, "[data-bulk-accept]");
    await confirmed();
    await vi.waitFor(() => expect(result()).toContain("Open 2 Staleness"));
    button("Show the citation check for 2 Staleness").click();
    await vi.waitFor(() => expect(result()).toContain("Citations: 2 Staleness"));
    expect(fetcher).toHaveBeenCalledWith(`/api/draft/gate?${new URLSearchParams({ draft: draft("ch-staleness") })}`, expect.anything());
    await vi.waitFor(() => expect(button("Open 2 Staleness")).toBeUndefined());
    restart();
    const again = await chaptersAt({ many });
    tick("ch-staleness");
    await settle();
    press(document, "[data-bulk-accept]");
    await confirmed();
    await vi.waitFor(() => expect(button("Open 2 Staleness")).toBeDefined());
    button("Open 2 Staleness").click();
    await vi.waitFor(() => expect(again.router.currentRoute.value.path).toBe("/drafts/twin-basics/ch-staleness"));
    expect(router).toBeDefined();
  });

  it("sends nothing when the dialog is cancelled, and disables Accept selected with nothing to accept", async () => {
    const { fetcher } = await chaptersAt();
    tick("ch-sync");
    await settle();
    expect(button("Accept selected").disabled).toBe(true);
    tick("ch-vocabulary");
    await settle();
    press(document, "[data-bulk-accept]");
    await vi.waitFor(() => expect(dialog()).not.toBeNull(), { timeout: 5000 });
    press(dialog(), "[data-confirm-cancel]");
    await settle();
    expect(posted(fetcher, "/api/draft/unit/accept-many")).toEqual([]);
    expect(document.querySelector("[data-book-result]")).toBeNull();
  });

  it("accepts the ready chapters of a part, never one whose gate fails", async () => {
    const many = acceptedMany([{ unit: "ch-vocabulary" }, { unit: "ch-staleness" }]);
    const { fetcher } = await chaptersAt({ many });
    expect(button("Accept ready (2)")).toBeDefined();
    const appendices = document.querySelector('[data-part="appendices"] [data-part-accept]') as HTMLButtonElement;
    expect([appendices.textContent!.trim(), appendices.disabled]).toEqual(["Accept ready (0)", true]);
    press(document.querySelector('[data-part="part-what"]')!, "[data-part-accept]");
    await vi.waitFor(() => expect(dialog()).not.toBeNull(), { timeout: 5000 });
    expect(posted(fetcher, "/api/confirm")).toEqual([{ route: "/api/draft/unit/accept-many", body: { book: BOOK, units: ["ch-vocabulary", "ch-staleness"] } }]);
    await confirmed();
    await vi.waitFor(() => expect(result()).toContain("Accepted 2 of 2."), { timeout: 5000 });
  });

  it("selects and clears every chapter shown from the header", async () => {
    await chaptersAt();
    tick("ch-sync");
    await settle();
    (document.querySelector('thead input[type="checkbox"]') as HTMLInputElement).click();
    await settle();
    expect(text()).toContain("6 selected");
    (document.querySelector('thead input[type="checkbox"]') as HTMLInputElement).click();
    await settle();
    const header = document.querySelector('thead input[type="checkbox"]') as HTMLInputElement;
    header.click();
    await settle();
    expect(text()).toContain("6 selected");
    header.click();
    await settle();
    expect(document.querySelector("[data-bulk]")).toBeNull();
    press(document, '[data-filter="stale"]');
    await settle();
    (document.querySelector('thead input[type="checkbox"]') as HTMLInputElement).click();
    await settle();
    expect(text()).toContain("1 selected");
    tick("ch-staleness");
    await settle();
    expect(document.querySelector("[data-bulk]")).toBeNull();
  });
});

describe("writing a chapter", () => {
  it("asks the agent to write the next chapter from the banner when it is not written", async () => {
    await chaptersAt({ pipeline: tablePipeline(["ch-drift"]) });
    button("Write chapter 1…").click();
    await vi.waitFor(() => expect(useAgentStore().draftText).toContain("Write “Vocabulary”"));
  });

  it("fills the agent's prompt from the unit's contract and sends nothing", async () => {
    const { fetcher } = await chaptersAt();
    press(row("ch-drift"), "[data-primary]");
    await vi.waitFor(() => expect(useAgentStore().draftText).toContain("Write “Vocabulary” (unit ch-vocabulary) in content/drafts/twin-basics/ch-vocabulary.md."));
    expect(useAgentStore().draftText).toContain("Establish the three levels.");
    expect(fetcher).toHaveBeenCalledWith(`/api/draft/unit/contract?${new URLSearchParams({ book: BOOK, unit: "ch-drift" })}`, expect.anything());
    expect(posted(fetcher, "/api/agent/prompt")).toEqual([]);
    expect(document.querySelector("[data-book-result]")).toBeNull();
  });

  it("says why when the contract cannot be read", async () => {
    await chaptersAt({ contract: 500 });
    press(row("ch-drift"), "[data-primary]");
    await vi.waitFor(() => expect(result()).toContain("The list could not load (500: boom)."));
    expect(useAgentStore().draftText).toBe("");
  });
});
