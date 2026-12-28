import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { button, citationsAt, click, DATA, HOLM, OVERVIEW, POSTERS, prepare, refusal, rows, serve, settled } from "./citations-fixture";
import { defaults } from "@/citations/query";
import { useConsoleStore } from "@/stores/console";
import { useLayoutStore } from "@/stores/layout";
import { AT, at, chips, clears, control, controls, field, filtersButton, named, open, openPanel, panel, press, status, tick, toolbar, type } from "./citations-toolbar-fixture";
import { unmountAll } from "./helpers";

beforeEach(prepare);
afterEach(() => {
  vi.useRealTimers();
  unmountAll();
});

const CITED = "cited_by_count:10..";
const [missing, influential] = DATA.whole.presets as [(typeof DATA.whole.presets)[number], (typeof DATA.whole.presets)[number]];

function preset(label: string): HTMLButtonElement {
  return button(label);
}

describe("the citations toolbar", () => {
  it.each(["table", `graph?around=${OVERVIEW}`])("stands above the %s, and not in a project without the file", async (name) => {
    const { server, citations } = await open(`/corpus/citations/${name}`, name === "table" ? {} : { around: DATA.around.one.around });
    expect(toolbar().compareDocumentPosition(filtersButton()) & Node.DOCUMENT_POSITION_CONTAINED_BY).toBeTruthy();
    expect(filtersButton().textContent!.trim()).toBe("Filters");
    expect(clears()).toHaveLength(0);
    server.network.mockResolvedValue(DATA.absent);
    citations.checkAgain();
    await settled();
    expect(toolbar()).toBeNull();
  });

  it("says how many papers are shown and how many an unknown value hides", async () => {
    await open(at(CITED), { papers: DATA.whole.papers.slice(0, 9), hidden_unknown: [{ name: "cited_by_count", count: 1 }], hidden_unknown_total: 1 });
    expect(status().textContent).toBe("9 of 11 papers 1 hidden: Cited by count unknown");
  });

  it("counts each name when several hide a paper", async () => {
    const hidden_unknown = [{ name: "cited_by_count", count: 1 }, { name: "gone", count: 2 }];
    await open(at(CITED), { hidden_unknown, hidden_unknown_total: 3 });
    expect(status().textContent).toContain("3 hidden: Cited by count unknown (1), gone unknown (2)");
  });

  it("keeps the old counts, marked busy, until the next answer", async () => {
    const { server, citations } = await open();
    expect(status().textContent).toBe("11 of 11 papers");
    expect(status().getAttribute("aria-busy")).toBe("false");
    let answer: (found: typeof DATA.reviews) => void = () => {};
    server.network.mockImplementation(() => new Promise((done) => (answer = done)));
    citations.setFilter("work_type", ["review"]);
    await settled();
    expect(status().textContent).toBe("11 of 11 papers");
    expect(status().getAttribute("aria-busy")).toBe("true");
    answer(DATA.reviews);
    await settled();
    expect(status().textContent).toBe("2 of 11 papers 1 hidden: Work type unknown");
    expect(status().getAttribute("aria-busy")).toBe("false");
  });

  it("has no counts beside a first answer that was refused", async () => {
    serve((ask) => (ask.filter?.length ? Promise.reject(refusal("usage", "No.")) : Promise.resolve({ ...DATA.whole })));
    await citationsAt(at("gone:1"));
    expect(status().textContent).toBe("");
    expect(clears()).toHaveLength(1);
  });

  it("clears one field by its chip, and moves the focus to the next chip, then to the Filters button", async () => {
    const { citations } = await open(at("title:twin", "work_type:article", "work_type:review", CITED));
    expect(chips()).toEqual(["Cited by count: ≥ 10", "Work type: article or review", "Title: twin"]);
    await click(named("Remove Cited by count"));
    expect(citations.settings.filters).toEqual(["title:twin", "work_type:article", "work_type:review"]);
    expect(document.activeElement).toBe(named("Remove Work type"));
    await click(named("Remove Title"));
    expect(document.activeElement).toBe(filtersButton());
    await click(named("Remove Work type"));
    expect(citations.settings.filters).toEqual([]);
    expect(document.activeElement).toBe(filtersButton());
  });

  it("has a chip for what is no filter at all, and removes it", async () => {
    const { citations } = await open(at("nonsense", ":x", "a:b:c"), { fields: [field("a", "text"), field("a:b", "text"), field("flag", "boolean")] });
    expect(chips()).toEqual(["A:B: c", "nonsense", ":x: x"]);
    await click(named("Remove nonsense"));
    await click(named("Remove :x"));
    expect(citations.settings.filters).toEqual(["a:b:c"]);
  });

  it("clears every filter and the find, and keeps the sort and the selected paper", async () => {
    const { citations } = await open(`${at(CITED)}&find=twin&sort=year&desc=1&sel=${HOLM}`);
    expect(named("Filter papers…").value).toBe("twin");
    await click(clears()[0]!);
    expect(citations.settings).toEqual({ ...defaults(), sort: "year", desc: true, sel: HOLM });
    expect(named("Filter papers…").value).toBe("");
    expect(document.activeElement).toBe(filtersButton());
    expect(clears()).toHaveLength(0);
  });

  it("offers Clear filters once beside no match, and for a find alone", async () => {
    serve();
    const { citations } = await citationsAt(at(POSTERS));
    expect(status().textContent).toBe("0 of 11 papers 1 hidden: Work type unknown");
    expect(document.querySelector("[data-citations-view]")!.textContent).toContain("No paper matches these filters.");
    expect(clears()).toHaveLength(1);
    await click(clears()[0]!);
    expect(document.activeElement).toBe(filtersButton());
    citations.settings.find = "twin";
    await settled();
    expect(clears()).toHaveLength(1);
  });

  it("finds 250 ms after the last key, at once on Enter, and keeps a space typed between words", async () => {
    const { citations, server } = await open();
    const box = named("Filter papers…");
    expect(box.placeholder).toBe("Filter papers…");
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    type(box, "digital ");
    vi.advanceTimersByTime(250);
    await settled();
    expect(citations.settings.find).toBe("digital");
    expect(box.value).toBe("digital ");
    expect(server.asks().at(-1)).toMatchObject({ find: "digital" });
    type(box, "digital twin");
    await press(box, "Enter");
    expect(citations.settings.find).toBe("digital twin");
    const asked = server.asks().length;
    vi.advanceTimersByTime(250);
    await settled();
    expect(server.asks()).toHaveLength(asked);
    type(box, "twin");
    box.dispatchEvent(new FocusEvent("blur"));
    expect(citations.settings.find).toBe("twin");
  });

  it("drops what was still being typed when the filters are cleared, a preset is pressed or a link opens", async () => {
    const { citations, router } = await open(at(CITED));
    const box = named("Filter papers…");
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    const ways = [
      () => click(clears()[0]!),
      () => click(preset(missing.label)),
      async () => {
        await router.push(at("work_type:review"));
        await settled();
      },
    ];
    for (const way of ways) {
      type(box, "half a wo");
      await way();
      vi.advanceTimersByTime(1000);
      await settled();
      expect(box.value).toBe("");
      expect(citations.settings.find).toBe("");
    }
  });

  it("drops a number still being typed when its own chip is removed", async () => {
    const { citations } = await open(at("year:2010.."));
    await openPanel();
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    type(named("Year from"), "2019");
    await click(named("Remove Year"));
    vi.advanceTimersByTime(1000);
    await settled();
    expect(citations.settings.filters).toEqual([]);
    expect(named("Year from").value).toBe("");
  });

  it("writes one console line for each answer, and leaves the console shut", async () => {
    const command = `chitragupta corpus citations --filter ${CITED}`;
    await open(undefined, { command });
    const log = useConsoleStore();
    useLayoutStore().setConsoleOpen(false);
    expect(log.entries).toEqual([]);
    await openPanel();
    type(named("Cited by count from"), "10");
    await press(named("Cited by count from"), "Enter");
    expect(log.entries).toMatchObject([{ command, text: "2 of 11 papers", failed: false }]);
    expect(useLayoutStore().consoleOpen).toBe(false);
  });
});

describe("the presets", () => {
  it("replace the filters, the find and the sort, read pressed only while the settings equal them, and clear when pressed again", async () => {
    const { citations } = await open(`${at(CITED)}&find=twin`);
    expect(toolbar().textContent).toContain("Show");
    await click(preset(missing.label));
    expect(citations.settings).toMatchObject({ filters: missing.filters, find: "", sort: missing.sort, desc: missing.desc });
    expect([missing, influential].map(({ label }) => preset(label).getAttribute("aria-pressed"))).toEqual(["true", "false"]);
    citations.adopt({ ...citations.settings, filters: [...missing.filters].reverse() });
    await settled();
    expect(preset(missing.label).getAttribute("aria-pressed")).toBe("true");
    for (const change of [{ find: "x" }, { desc: !missing.desc }, { sort: "year" }, { filters: missing.filters.slice(1) }]) {
      citations.adopt({ ...defaults(), filters: missing.filters, sort: missing.sort, desc: missing.desc, ...change });
      await settled();
      expect(preset(missing.label).getAttribute("aria-pressed")).toBe("false");
    }
    await click(preset(influential.label));
    await click(preset(influential.label));
    expect(citations.settings.filters).toEqual([]);
    expect(preset(influential.label).getAttribute("aria-pressed")).toBe("false");
  });

  it("are only those the network offers", async () => {
    await open(undefined, { presets: [influential] });
    expect(preset(missing.label)).toBeUndefined();
    expect(preset(influential.label)).toBeDefined();
    unmountAll();
    await open(undefined, { presets: [] });
    expect(toolbar().textContent).not.toContain("Show");
  });

  it("stand at the top of the panel on the narrow tier, with the search box across the page", async () => {
    await open(AT, {}, 390);
    expect(preset(missing.label)).toBeUndefined();
    expect(named("Filter papers…").className).toContain("w-full");
    const drawn = await openPanel();
    expect(drawn.className).toContain("max-w-[calc(100vw-1rem)]");
    expect(preset(missing.label).compareDocumentPosition(controls()[0]!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    await click(preset(missing.label));
    expect(panel()).not.toBeNull();
    expect(tick("Kind", "external").checked).toBe(true);
    expect(control("Kind")).toBeDefined();
    expect(rows()).toEqual(DATA.reviews.papers.map((paper) => paper.id));
  });
});
