import { redo, undo } from "@codemirror/commands";
import { getActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

import { recheckSources } from "@/api/sources";
import { EDITED, RECHECKING, settledBy } from "@/cards/settled";
import type { CardRow } from "@/cards/types";

import * as fake from "./cards-data";
import { FACTORY } from "./corpus-data";
import { comment, setUpFeedback, tell as tellFeedback, told } from "./feedback-data";
import { settle } from "./landing-dom";
import { answered, card as rewrite, ready, setUpRewrites } from "./rewrite-cards-data";
import { click, deferred, MENU, opened, reopened, section, setUp, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));
vi.mock("@/api/rewrite", () => ({ askRewrite: vi.fn(), refineRewrite: vi.fn(), rewriteState: vi.fn(), forgetRewrites: vi.fn() }));
vi.mock("@/api/draftText", async (original) => {
  const real = await original<typeof import("@/api/draftText")>();
  return { ...real, saveDraftText: vi.fn(real.saveDraftText) };
});
vi.mock("@/api/uncited", () => ({ searchPassages: vi.fn(), getUncitedCards: vi.fn(() => new Promise(() => undefined)), refileUncited: vi.fn() }));
vi.mock("@/api/verbatim", () => ({ getVerbatimCards: vi.fn(() => new Promise(() => undefined)), refileVerbatim: vi.fn(), runVerbatim: vi.fn() }));

const settledRow = (id: string, line: number, settled: string | null): CardRow => ({ ...fake.row(id, line), settled });
const header = () => text(document.querySelector("[data-cards-head] > div > span"));
const insert = async (at: string, words: string) => {
  view().dispatch({ changes: { from: view().state.doc.toString().indexOf(at), insert: words } });
  await settle();
};
const back = async () => {
  undo(view());
  await settle();
};

describe("a settled row in the card panel", () => {
  beforeEach(() => vi.stubGlobal("innerWidth", 1440));
  afterEach(() => {
    fake.unmountEach();
    document.body.innerHTML = "";
    localStorage.clear();
  });

  it("is one muted line with its type and its place, no buttons, and is not counted", async () => {
    const rows = ref([fake.row("n1", 1), settledRow("n2", 20, EDITED)]);
    panelOf(rows);
    await settle();
    const row = fake.one('[data-fake="n2"]');
    expect(text(row)).toBe(`Notes${EDITED} line 20`);
    expect(row.className).toContain("text-muted-foreground");
    expect(row.querySelectorAll("button")).toHaveLength(1);
    expect([fake.expanded("n1"), fake.expanded("n2")]).toEqual(["true", "false"]);
    expect(header()).toBe("Cards · 1");
    await fake.menu();
    expect(fake.texts(`${fake.MENU} [data-chip]`)).toEqual(["All 1", "Bad 0", "Mild 1"]);
  });

  it("opens when pressed, and comes back as it was once it is not settled", async () => {
    const rows = ref([fake.row("n1", 1), fake.row("n2", 2)]);
    panelOf(rows);
    await settle();
    await fake.click('[data-fake="n2"] [data-row-toggle]');
    rows.value = [rows.value[0]!, settledRow("n2", 2, EDITED)];
    await settle();
    expect(fake.expanded("n2")).toBe("false");
    expect(text(fake.one("[data-card-group] > div"))).toContain("Lines 1–2 · 1");
    await fake.click('[data-fake="n2"] [data-row-toggle]');
    expect(fake.one('[data-detail="n2"]')).not.toBeNull();
    rows.value = [rows.value[0]!, fake.row("n2", 2)];
    await settle();
    expect(fake.expanded("n2")).toBe("true");
    rows.value = [rows.value[0]!, settledRow("n2", 2, EDITED)];
    await settle();
    expect(fake.expanded("n2")).toBe("false");
  });

  it("puts no dot beside the text, and is counted by a filter made for it alone", async () => {
    const rows = ref([settledRow("n1", 1, EDITED)]);
    const filters = [
      { key: "all", label: "All", test: () => true },
      { key: "edited", label: "Edited", test: () => true, settled: true as const },
    ];
    const { dots } = fake.panel([fake.kind("Notes", rows, ["edit"], { filters })]);
    await settle();
    await fake.click("[data-cards-hide]");
    expect(dots.mock.lastCall?.[0] ?? []).toEqual([]);
    await fake.menu();
    expect(fake.texts(`${fake.MENU} [data-chip]`)).toEqual(["All 0", "Edited 1"]);
  });

  it("says when it is checked: at the save, or now", () => {
    expect([settledBy(true, false), settledBy(true, true), settledBy(false, true), settledBy(false, false)]).toEqual([EDITED, EDITED, RECHECKING, null]);
    expect([EDITED, RECHECKING]).toEqual(["edited · checked when you save", "re-checking…"]);
  });
});

function panelOf(rows: ReturnType<typeof fake.notes>): void {
  fake.panel([fake.kind("Notes", rows)]);
}

describe("editing a card's sentence folds the card", () => {
  beforeEach(setUp);
  afterEach(tearDown);

  const source = () => document.querySelector<HTMLElement>(`[data-source-card][data-state="edited"]`);

  it("a Source card, and Undo brings it back with its count", async () => {
    await opened();
    const before = header();
    await insert("schedule", "often ");
    expect(text(source())).toContain(EDITED);
    expect(text(source())).not.toContain(FACTORY);
    expect(source()!.querySelectorAll("button")).toHaveLength(1);
    expect(header()).not.toBe(before);
    expect((await section("Sources")).textContent).toContain("Edited 1");
    expect(document.querySelector(MENU)).not.toBeNull();
    await back();
    expect(source()).toBeNull();
    expect(header()).toBe(before);
  });

  it("alone, also after the draft is left unsaved and opened again", async () => {
    const { wrapper, router } = await opened();
    await insert("schedule", "often ");
    const before = header();
    const pinia = getActivePinia()!;
    wrapper.unmount();
    await reopened(pinia, router);
    expect(header()).toBe(before);
    expect(document.querySelectorAll("[data-source-card] [data-settled]")).toHaveLength(1);
  });

  it("a Source card says re-checking after the save, until the check answers", async () => {
    await opened();
    const pending = deferred();
    vi.mocked(recheckSources).mockReturnValueOnce(pending.promise);
    await insert("schedule", "often ");
    await click(document.querySelector("[data-editor-save]")!);
    expect(text(source())).toContain("re-checking…");
    pending.done();
  });

  it("a Feedback comment, which can still be discarded", async () => {
    setUpFeedback();
    await opened();
    await tellFeedback(told([comment("aaaa1111")]));
    const card = () => document.querySelector<HTMLElement>('[data-feedback-card="aaaa1111"]');
    await insert("keeps its state", "always ");
    expect(text(card())).toContain(EDITED);
    await click(card()!.querySelector<HTMLElement>("[data-row-toggle]")!);
    await click([...card()!.querySelectorAll("button")].find((found) => text(found) === "Discard")!);
    expect(card()).toBeNull();
  });

  it("no Rewrite whose row was only closed, which keeps its Reject", async () => {
    setUpRewrites();
    await ready();
    await answered();
    await click(rewrite()!.querySelector<HTMLElement>("[data-row-toggle]")!);
    await click([...rewrite()!.querySelectorAll("button")].find((found) => text(found) === "Reject")!);
    expect(rewrite()).toBeNull();
  });

  it("a Rewrite, which can still be rejected, and an accepted one says so", async () => {
    setUpRewrites();
    await ready();
    await answered();
    await insert("keeps its state", "always ");
    expect(text(rewrite())).toContain(EDITED);
    await back();
    await click([...rewrite()!.querySelectorAll("button")].find((found) => text(found) === "Accept")!);
    expect(text(rewrite())).toContain("accepted, save to keep");
    expect(rewrite()!.querySelector("[data-settled]")).not.toBeNull();
    await back();
    expect(rewrite()!.querySelector("[data-settled]")).toBeNull();
    redo(view());
    await settle();
    expect(rewrite()!.querySelector("[data-settled]")).not.toBeNull();
  });

});
