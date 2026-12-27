import { undo } from "@codemirror/commands";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { type Ref, ref } from "vue";

import { getSources } from "@/api/sources";
import { forgetHidden } from "@/cards/hidden";
import { EDITED } from "@/cards/settled";
import type { CardRow } from "@/cards/types";

import * as fake from "./cards-data";
import { SYNC } from "./corpus-data";
import { settle } from "./landing-dom";
import { by, sources } from "./sources-data";
import { opened, row, setUp, tearDown, text, view } from "./sources-dom";
import { opened as openedStyle, card as styleCard } from "./style-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/coverage", () => ({ getCandidates: vi.fn(() => new Promise(() => undefined)), rejectCandidate: vi.fn(), runCoverage: vi.fn(), unrejectCandidate: vi.fn() }));
vi.mock("@/api/uncited", () => ({ searchPassages: vi.fn(), getUncitedCards: vi.fn(() => new Promise(() => undefined)), refileUncited: vi.fn() }));
vi.mock("@/api/verbatim", () => ({ getVerbatimCards: vi.fn(() => new Promise(() => undefined)), refileVerbatim: vi.fn(), runVerbatim: vi.fn() }));

const CROSS = '[aria-label="Hide for now"]';
const hideable = (id: string, line: number, hide = id): CardRow => ({ ...fake.row(id, line), hide });
const cross = (id: string) => fake.one(`[data-fake="${id}"] ${CROSS}`);
const said = () => text(document.querySelector("[data-hidden-rows]"));
const header = () => text(document.querySelector("[data-cards-head] > div > span"));
const toggleOf = (id: string) => fake.one(`[data-fake="${id}"] [data-row-toggle]`);

async function press(target: HTMLElement): Promise<void> {
  target.focus();
  target.click();
  await settle();
}
const show = () => press(document.querySelector<HTMLElement>("[data-hidden-rows] button")!);

describe("hiding a card for now", () => {
  beforeEach(() => {
    vi.stubGlobal("innerWidth", 1440);
    vi.stubGlobal("fetch", vi.fn());
  });
  afterEach(() => {
    fake.unmountEach();
    forgetHidden();
    document.body.innerHTML = "";
    localStorage.clear();
    vi.unstubAllGlobals();
  });

  const drawn = async (rows: Ref<CardRow[]>, draft?: string) => {
    const made = fake.panel([fake.kind("Notes", rows)], "edit", draft);
    await settle();
    return made;
  };

  it("takes the row out of the list, the counts and the dots, says how many are hidden, and writes nothing", async () => {
    const { dots } = await drawn(ref([hideable("n1", 1), hideable("n2", 20), fake.row("n3", 40)]));
    const stored = JSON.stringify([{ ...localStorage }, { ...sessionStorage }]);
    expect(document.querySelector("[data-hidden-rows]")).toBeNull();
    await press(cross("n1"));
    expect(fake.rowIds()).toEqual(["n2", "n3"]);
    expect(header()).toBe("Cards · 2");
    expect(said()).toBe("1 hidden until you reload · Show");
    await fake.menu();
    expect(fake.texts(`${fake.MENU} [data-chip]`)).toEqual(["All 2", "Bad 0", "Mild 2"]);
    expect(fetch).not.toHaveBeenCalled();
    expect(JSON.stringify([{ ...localStorage }, { ...sessionStorage }])).toBe(stored);
    await fake.click("[data-cards-hide]");
    expect(dots.mock.lastCall![0]).toEqual([
      { at: 20, tone: "blue" },
      { at: 40, tone: "blue" },
    ]);
  });

  it("moves the focus to the next row, to the one before after the last, and to Show with none left", async () => {
    await drawn(ref([hideable("n1", 1), hideable("n2", 20), hideable("n3", 40)]));
    await press(cross("n1"));
    expect(document.activeElement).toBe(toggleOf("n2"));
    await press(cross("n3"));
    expect(document.activeElement).toBe(toggleOf("n2"));
    await press(cross("n2"));
    expect(said()).toBe("3 hidden until you reload · Show");
    expect(text(document.activeElement)).toBe("Show");
  });

  it("brings all of them back by Show, with the focus on the first", async () => {
    await drawn(ref([fake.row("n0", 1), hideable("n1", 10), hideable("n2", 20)]));
    await press(cross("n2"));
    await press(cross("n1"));
    await show();
    expect(fake.rowIds()).toEqual(["n0", "n1", "n2"]);
    expect(document.activeElement).toBe(toggleOf("n1"));
    expect(document.querySelector("[data-hidden-rows]")).toBeNull();
  });

  it("puts the focus on the panel's own button when a filter keeps back what Show brings back", async () => {
    await drawn(ref([hideable("n1", 1), { ...fake.row("n2", 20, 3) }]));
    await press(cross("n1"));
    await fake.menu();
    await fake.click(`${fake.MENU} [data-chip="bad"]`);
    await show();
    expect(document.querySelector("[data-hidden-rows]")).toBeNull();
    expect(document.activeElement).toBe(fake.one("[data-cards-hide]"));
  });

  it("offers no × on a row that names nothing to hide, or that is settled", async () => {
    await drawn(ref([fake.row("n1", 1), { ...hideable("n2", 20), settled: EDITED }]));
    expect(document.querySelector(CROSS)).toBeNull();
  });

  it("keeps a row hidden in the draft's other view, in an editor opened again, when its line moves, and while it is edited", async () => {
    const rows = ref([hideable("n1", 1), fake.row("n2", 20)]);
    await drawn(rows);
    await press(cross("n1"));
    fake.unmountEach();
    rows.value = [{ ...hideable("moved", 9, "n1"), settled: EDITED }, fake.row("n2", 20)];
    await drawn(rows);
    expect(fake.rowIds()).toEqual(["n2"]);
    fake.unmountEach();
    await drawn(rows, "content/drafts/other.md");
    expect(fake.rowIds()).toEqual(["moved", "n2"]);
  });

  it("hides one of two alike, and counts only what is still there", async () => {
    const rows = ref([hideable("a", 1, "same"), hideable("b", 20, "same"), hideable("c", 40)]);
    await drawn(rows);
    await press(cross("b"));
    await press(cross("c"));
    expect(fake.rowIds()).toEqual(["a"]);
    expect(said()).toBe("2 hidden until you reload · Show");
    rows.value = rows.value.slice(0, 2);
    await settle();
    expect(said()).toBe("1 hidden until you reload · Show");
  });
});

describe("the card types that can be hidden", () => {
  beforeEach(setUp);
  afterEach(() => {
    tearDown();
    forgetHidden();
  });

  it("no accepted Source card, and the others", async () => {
    vi.mocked(getSources).mockResolvedValue(sources({ cards: by(SYNC, { state: "accepted", accepted_ids: ["x"] }) }));
    await opened();
    await fake.click('[data-cards-filters-toggle]');
    await fake.click('[aria-label="Sources"] [data-chip="accepted"]');
    expect(row(SYNC).querySelector(CROSS)).toBeNull();
    await fake.click('[aria-label="Sources"] [data-chip="all"]');
    expect(document.querySelector(`[data-source-card] ${CROSS}`)).not.toBeNull();
  });

  it("a Style finding, which an edit of its sentence and its Undo do not bring back", async () => {
    await openedStyle();
    await press(styleCard("w.0001").querySelector<HTMLElement>(CROSS)!);
    expect(styleCard("w.0001")).toBeNull();
    view().dispatch({ changes: { from: view().state.doc.toString().indexOf("utilize"), insert: "x" } });
    await settle();
    expect(styleCard("w.0001")).toBeNull();
    undo(view());
    await settle();
    expect(styleCard("w.0001")).toBeNull();
    await show();
    expect(styleCard("w.0001")).not.toBeNull();
  });
});
