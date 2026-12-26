import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getSources } from "@/api/sources";
import { getPoints, settlePoint } from "@/api/skeleton";
import { useConfirmStore } from "@/stores/confirm";

import { settle } from "./landing-dom";
import { BUDGET, DRAFT, MISMATCH, points, TEXT } from "./skeleton-data";
import { card, doc, problem, shown } from "./skeleton-dom";
import { sources } from "./sources-data";
import { click, disk, setUp, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/skeleton", async (original) => ({ ...(await original<typeof import("@/api/skeleton")>()), getPoints: vi.fn(), settlePoint: vi.fn() }));

describe("what the author answers on a card", () => {
  beforeEach(() => {
    setUp();
    disk.text = TEXT;
    vi.mocked(getSources).mockResolvedValue({ ...sources(), cards: [] });
  });
  afterEach(tearDown);

  it("records an answer about a rewording and reads the points again", async () => {
    await shown();
    vi.mocked(settlePoint).mockResolvedValue(points());
    vi.mocked(getPoints).mockResolvedValue(points({ uncertain: [] }));
    await click(card("reworded").querySelector<HTMLElement>("[data-same]")!);
    await vi.waitFor(() => expect(card("reworded")).toBeNull());
    expect(settlePoint).toHaveBeenCalledWith(DRAFT, "0a1b2c3d", "same");
  });

  it("says why an answer was not recorded", async () => {
    await shown();
    vi.mocked(settlePoint).mockRejectedValue(new TypeError("network"));
    await click(card("reworded").querySelector<HTMLElement>("[data-cut]")!);
    await vi.waitFor(() => expect(problem()).toContain("network"));
    expect(settlePoint).toHaveBeenLastCalledWith(DRAFT, "0a1b2c3d", "cut");
    expect(card("reworded").querySelector<HTMLButtonElement>("[data-cut]")!.disabled).toBe(false);
  });

  it("gives the outline the draft's heading through its confirmation", async () => {
    await shown();
    const asked = vi.spyOn(useConfirmStore(), "open").mockResolvedValue(null);
    await click(card("heading").querySelector<HTMLElement>("[data-use-drafts]")!);
    expect(asked).toHaveBeenCalledWith("/api/draft/dossier/rename-heading/apply", { draft: DRAFT, old: "The age", new: "How old" }, { action: "Use the draft's heading", open: false });
    expect(doc()).toBe(TEXT);
  });

  it("gives the open text the outline's heading", async () => {
    await shown();
    await click(card("heading").querySelector<HTMLElement>("[data-use-outlines]")!);
    expect(doc()).toBe(TEXT.replace("## How old", "## The age"));
    expect(card("heading").hasAttribute("data-edited")).toBe(true);
  });

  it("asks no more about a heading left as it is", async () => {
    await shown({ heading_mismatches: [MISMATCH, { outline: "Gone", draft: null, line: null, reason: "no_match" }] });
    const alone = [...document.querySelectorAll<HTMLElement>('[data-kind="heading"]')].find((one) => one.textContent!.includes("Gone"))!;
    expect(text(alone)).toContain("No heading of the draft is like it.");
    expect(alone.querySelector("[data-use-drafts]")).toBeNull();
    await click(alone.querySelector<HTMLElement>("[data-leave-both]")!);
    expect(document.querySelectorAll('[data-kind="heading"]')).toHaveLength(1);
  });

  it("goes to the objectives, and to a paragraph it could not read", async () => {
    await shown();
    const line = () => view().state.doc.lineAt(view().state.selection.main.head).number;
    await click(card("objective").querySelector<HTMLElement>("[data-go-objectives]")!);
    expect(line()).toBe(5);
    await click(card("unread").querySelector<HTMLElement>("[data-edit-here]")!);
    expect(line()).toBe(19);
  });

  it("keeps a budget's card on its point as the text above it grows", async () => {
    await shown();
    view().dispatch({ changes: { from: 0, insert: "New.\n\n" } });
    await settle();
    expect(card("reworded").hasAttribute("data-edited")).toBe(false);
    expect(BUDGET.line).toBe(16);
  });
});
