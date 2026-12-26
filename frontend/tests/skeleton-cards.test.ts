import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getSources } from "@/api/sources";
import { getPoints } from "@/api/skeleton";
import { usePointsStore } from "@/stores/points";

import { settle } from "./landing-dom";
import { BARE, CLAIM, DRAFT, LOOP, NOTHING_LEFT, point, points, SYNC, TEXT } from "./skeleton-data";
import { card, doc, problem, shown } from "./skeleton-dom";
import { sources } from "./sources-data";
import { button, click, disk, opened, setUp, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/skeleton", async (original) => ({ ...(await original<typeof import("@/api/skeleton")>()), getPoints: vi.fn(), settlePoint: vi.fn() }));

describe("the Skeleton cards", () => {
  beforeEach(() => {
    setUp();
    disk.text = TEXT;
    vi.mocked(getSources).mockResolvedValue({ ...sources(), cards: [] });
  });
  afterEach(tearDown);

  it("shows each question on a card of its own, in the design's words", async () => {
    await shown();
    expect([...document.querySelectorAll("[data-skeleton-card]")].map((one) => one.getAttribute("data-kind")).sort()).toEqual(["claim", "heading", "objective", "pick", "reworded", "support", "unread"]);
    expect(text(card("claim"))).toContain(`Claim without a source · from your outline“${CLAIM.text}”`);
    expect(text(card("pick"))).toContain(`Pick not used · ${SYNC}, p. 1“${LOOP}”`);
    expect(text(card("reworded"))).toContain("Was: The network sets the budget.Now: The budget is a decision.");
    expect(text(card("objective"))).toContain("Objective with no section · Objective 1");
    expect(text(card("support"))).toContain("It cites no source.");
    expect(text(card("unread"))).toContain("Not read as a point“A stray paragraph.”");
    expect([...card("heading").querySelectorAll("button")].map((one) => text(one)).slice(1)).toEqual(["Use the draft's heading", "Use the outline's heading", "Leave both"]);
  });

  it("folds a card and opens it again from Settle…", async () => {
    await shown();
    await click(card("claim").querySelector<HTMLElement>("[data-row-toggle]")!);
    expect(card("claim").querySelector("[data-words]")).toBeNull();
    await click(button(card("claim"), "Settle…"));
    expect(card("claim").querySelector("[data-words]")).not.toBeNull();
  });

  it("is on no draft that is not a skeleton", async () => {
    vi.mocked(getPoints).mockResolvedValue(points());
    await opened();
    await usePointsStore().refresh(DRAFT);
    await settle();
    expect(document.querySelector('[data-type-chip="Skeleton"]')).toBeNull();
  });

  it("opens Query with a claim's words", async () => {
    const { router } = await shown();
    await click(card("claim").querySelector<HTMLElement>("[data-find]")!);
    await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe(`/corpus/query?q=${CLAIM.text.replaceAll(" ", "+")}`));
  });

  it("opens Query with a bare point's words", async () => {
    const { router } = await shown();
    await click(card("support").querySelector<HTMLElement>("[data-find]")!);
    await vi.waitFor(() => expect(router.currentRoute.value.query.q).toBe(BARE.text));
  });

  it("keeps a claim as uncited in the open text alone, and waits for the save", async () => {
    await shown();
    await click(card("claim").querySelector<HTMLElement>("[data-uncited]")!);
    expect(doc()).toBe(TEXT.replace(`**Not grounded:** ${CLAIM.text}`, `**Point:** ${CLAIM.text}\n(uncited)`));
    expect(card("claim").hasAttribute("data-edited")).toBe(true);
    expect(text(card("claim"))).toContain("edited · checked when you save");
    await click(card("claim").querySelector<HTMLElement>("[data-row-toggle]")!);
    expect(text(card("claim"))).toContain("looked at again after you save");
    expect(text(document.querySelector("section"))).toContain("Unsaved changes");
    await click(card("support").querySelector<HTMLElement>("[data-uncited]")!);
    expect(doc()).toContain(`**Point:** ${BARE.text}\n(uncited)\n`);
  });

  it("offers Keep as uncited in no other genre, nor for a point that cites", async () => {
    await shown({ genre: "survey", unsupported: [{ entry: BARE, fault: "uncited_in_survey", missing: [] }] });
    expect(document.querySelector("[data-uncited]")).toBeNull();
    expect(text(card("support"))).toContain("every point of a survey needs a source");
    tearDown();
    setUp();
    disk.text = TEXT;
    await shown({ unsupported: [{ entry: BARE, fault: "no_evidence", missing: [SYNC] }] });
    expect(card("support").querySelector("[data-uncited]")).toBeNull();
    expect(text(card("support"))).toContain(`evidence.md has no block for ${SYNC}.`);
  });

  it("drops a claim's paragraph with its blank line, its card going too, and Undo brings both back", async () => {
    await shown();
    await click(card("claim").querySelector<HTMLElement>("[data-drop]")!);
    expect(doc()).toBe(TEXT.replace(`**Not grounded:** ${CLAIM.text}\n\n`, ""));
    expect(card("claim")).toBeNull();
    const { undo } = await import("@codemirror/commands");
    undo(view());
    await settle();
    expect(doc()).toBe(TEXT);
    expect(card("claim")).not.toBeNull();
  });

  it("drops the last paragraph with the blank lines before it", async () => {
    await shown();
    await click(card("support").querySelector<HTMLElement>("[data-drop]")!);
    expect(doc().endsWith("A stray paragraph.\n")).toBe(true);
  });

  it("empties a text that is that paragraph alone", async () => {
    disk.text = "**Point:** A bare point.\n";
    await shown({ ...NOTHING_LEFT, entries: [point(BARE.text, 1)], unsupported: [{ entry: point(BARE.text, 1), fault: "no_source", missing: [] }] });
    await click(card("support").querySelector<HTMLElement>("[data-drop]")!);
    expect(doc()).toBe("");
  });

  it("changes nothing where the open text no longer reads as the points say", async () => {
    await shown();
    disk.text = TEXT;
    vi.mocked(getPoints).mockResolvedValue(points({ entries: [{ ...CLAIM, text: "Something else." }, BARE], unused_picks: [], uncertain: [] }));
    await usePointsStore().refresh(DRAFT);
    await settle();
    for (const act of ["[data-uncited]", "[data-drop]"]) {
      await click(card("claim").querySelector<HTMLElement>(act)!);
      expect(problem()).toContain("The text here changed since the skeleton was read.");
    }
    expect(doc()).toBe(TEXT);
  });
});
