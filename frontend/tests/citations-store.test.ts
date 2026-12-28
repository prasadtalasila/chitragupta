import { flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as citationsApi from "@/api/citations";
import { Refusal } from "@/api/client";
import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import { defaults } from "@/citations/query";
import { useCitationsStore } from "@/stores/citations";
import { useConsoleStore } from "@/stores/console";
import { useLayoutStore } from "@/stores/layout";

import { ANOMALY, DATA, HOLM, OVERVIEW, POSTERS, refusal, REVIEWS, serve } from "./citations-fixture";

beforeEach(() => setActivePinia(createPinia()));

async function ready() {
  const server = serve();
  const store = useCitationsStore();
  store.enter();
  await flushPromises();
  return { server, store };
}

describe("the citations store", () => {
  it("asks nothing until the group is entered, then once, and shows the whole network", async () => {
    const server = serve();
    const store = useCitationsStore();
    await flushPromises();
    expect(server.network).not.toHaveBeenCalled();
    store.enter();
    await flushPromises();
    expect(server.asks()).toEqual([{}]);
    expect(store.whole).toMatchObject({ value: DATA.whole, state: "ready" });
    expect(store.shown).toMatchObject({ value: DATA.whole, state: "ready" });
    expect(store.paper.state).toBe("idle");
    expect(server.paper).not.toHaveBeenCalled();
    expect(useConsoleStore().entries).toEqual([]);
  });

  it("asks for nothing more while there is no network", async () => {
    const server = serve(() => Promise.resolve(DATA.absent));
    const store = useCitationsStore();
    store.adopt({ ...defaults(), filters: [REVIEWS], find: "x", sort: "year", desc: true, sel: HOLM });
    store.enter();
    await flushPromises();
    expect(server.asks()).toEqual([{}]);
    expect(server.paper).not.toHaveBeenCalled();
    expect([store.shown.state, store.paper.state]).toEqual(["idle", "idle"]);
  });

  it("asks for a filter, a find and a sort together, and writes one line to a closed console", async () => {
    const { server, store } = await ready();
    useLayoutStore().setConsoleOpen(false);
    store.setFilter("work_type", ["review"]);
    store.settings.find = " twin ";
    store.sortBy("year", true);
    await flushPromises();
    expect(server.asks().slice(1)).toEqual([{ filter: [REVIEWS], find: "twin", sort: "year", desc: "true" }]);
    expect(useConsoleStore().entries.map((entry) => entry.text)).toEqual(["11 of 11 papers"]);
    expect(useLayoutStore().consoleOpen).toBe(false);
  });

  it("makes no request for a find of spaces alone", async () => {
    const { server, store } = await ready();
    store.settings.find = "  ";
    await flushPromises();
    expect(server.asks()).toHaveLength(1);
  });

  it("replaces one name's filters and leaves the others, telling names apart by the longest declared", async () => {
    const fields = [...DATA.whole.fields, ...["year: built"].map((name) => ({ name, label: name, kind: "text" as const, known: 0, min: null, max: null, choices: [] }))];
    serve(() => Promise.resolve({ ...DATA.whole, fields }));
    const store = useCitationsStore();
    store.setFilter("year", ["2020.."]);
    expect(store.settings.filters).toEqual(["year:2020.."]);
    store.enter();
    await flushPromises();
    store.setFilter("year: built", ["x"]);
    store.setFilter("year", ["2021", "2022"]);
    expect(store.settings.filters).toEqual(["year: built:x", "year:2021", "year:2022"]);
    store.setFilter("year", []);
    expect(store.settings.filters).toEqual(["year: built:x"]);
  });

  it("applies a preset's own values over the filters and the find", async () => {
    const { store } = await ready();
    store.settings.find = "twin";
    store.applyPreset("missing");
    const preset = DATA.whole.presets[0]!;
    expect(store.settings).toMatchObject({ filters: preset.filters, sort: preset.sort, desc: preset.desc, find: "" });
    store.settings.filters.push("x:y");
    expect(DATA.whole.presets[0]!.filters).not.toContain("x:y");
  });

  it("ignores a preset the network does not offer", async () => {
    serve(() => Promise.resolve({ ...DATA.whole, presets: [] }));
    const store = useCitationsStore();
    store.applyPreset("missing");
    store.enter();
    await flushPromises();
    store.applyPreset("missing");
    expect(store.settings.filters).toEqual([]);
  });

  it("clears the filters and the find, and a sort only when the network lacks it", async () => {
    const { store } = await ready();
    for (const [sort, left] of [["year", "year"], ["name", "name"], ["gone", null]] as const) {
      store.adopt({ ...defaults(), filters: ["gone:1"], find: "x", sort, desc: true, sel: HOLM });
      store.clearFilters();
      expect(store.settings).toEqual({ ...defaults(), filters: [], find: "", sort: left, desc: left !== null, sel: HOLM });
    }
    store.adopt({ ...defaults(), filters: ["gone:1"] });
    store.clearFilters();
    await flushPromises();
    expect(store.shown.value).toEqual(DATA.whole);
  });

  it("drops a sort a rewritten file no longer has, although the network held still names it", async () => {
    const { server, store } = await ready();
    server.network.mockImplementation((ask) => (ask.sort ? Promise.reject(refusal("usage", "The network has no attribute year.")) : Promise.resolve({ ...DATA.whole })));
    store.setFilter("work_type", ["review"]);
    store.sortBy("year", true);
    await flushPromises();
    expect(store.shown.state).toBe("error");
    store.clearFilters();
    await flushPromises();
    expect(store.settings).toMatchObject({ filters: [], sort: null, desc: false });
    expect(store.shown).toMatchObject({ value: DATA.whole, state: "ready" });
  });

  it("takes a sort's direction from the sort last asked for, else from the answer shown", async () => {
    const { store } = await ready();
    store.sortBy("corpus_links", true);
    expect(store.settings).toMatchObject({ sort: "corpus_links", desc: false });
    store.sortBy("corpus_links", true);
    expect(store.settings.desc).toBe(true);
    store.sortBy("name", false);
    expect(store.settings).toMatchObject({ sort: "name", desc: false });
  });

  it("leaves the last choice shown when answers arrive out of order", async () => {
    const pending: ((found: CitationsNetwork) => void)[] = [];
    serve((ask) => (ask.filter ? new Promise((resolve) => pending.push(resolve)) : Promise.resolve(DATA.whole)));
    const store = useCitationsStore();
    store.enter();
    await flushPromises();
    store.setFilter("work_type", ["review"]);
    await nextTick();
    store.setFilter("work_type", ["poster"]);
    await nextTick();
    pending[1]!(DATA.none);
    await flushPromises();
    pending[0]!(DATA.reviews);
    await flushPromises();
    expect(store.shown.value).toEqual(DATA.none);
  });

  it("keeps the old rows while an answer is on its way and after a refusal or silence, with the state and the reason", async () => {
    const { store } = await ready();
    let fail: (error: Error) => void = () => {};
    vi.spyOn(citationsApi, "getCitations").mockImplementation(() => new Promise((_, reject) => (fail = reject)));
    store.setFilter("gone", ["1"]);
    await nextTick();
    expect(store.shown).toMatchObject({ value: DATA.whole, state: "loading" });
    fail(refusal("usage", "The network has no attribute gone."));
    await flushPromises();
    expect(store.shown).toMatchObject({ value: DATA.whole, state: "error", problem: "The network has no attribute gone." });
    expect(useConsoleStore().last).toMatchObject({ title: "corpus citations", failed: true });
    store.shown.retry();
    fail(new Refusal("no answer"));
    await flushPromises();
    expect(store.shown).toMatchObject({ value: DATA.whole, state: "offline" });
  });

  it("reads the file again on Check again and on entering afresh, the filtered rows and the paper with it", async () => {
    const { server, store } = await ready();
    store.select(HOLM);
    store.setFilter("work_type", ["review"]);
    await flushPromises();
    expect(server.asks()).toHaveLength(2);
    store.checkAgain();
    await flushPromises();
    expect(server.asks()).toHaveLength(4);
    expect(server.paper).toHaveBeenCalledTimes(2);
    store.enter();
    await flushPromises();
    expect(server.asks()).toHaveLength(4);
    store.leave();
    await nextTick();
    expect([store.whole.value, store.shown.value, store.paper.value]).toEqual([null, null, null]);
    store.enter();
    await flushPromises();
    expect(server.asks()).toHaveLength(6);
  });

  it("asks for the chosen paper without a console line, and says when the network no longer holds it", async () => {
    const { server, store } = await ready();
    store.select(HOLM);
    await flushPromises();
    expect(store.paper.value).toEqual(DATA.paper[HOLM]);
    store.select("W1");
    await flushPromises();
    expect(store.paper).toMatchObject({ value: null, state: "error", problem: "This paper is no longer in the network." });
    server.paper.mockRejectedValue(refusal("locked", "The ledger is busy."));
    store.select(ANOMALY);
    await flushPromises();
    expect(store.paper.problem).toBe("The ledger is busy.");
    store.select(null);
    await nextTick();
    expect(store.paper).toMatchObject({ value: null, state: "idle" });
    expect(useConsoleStore().entries).toEqual([]);
  });

  it("goes back to the missing-file message when the file goes while the page is open", async () => {
    const { store } = await ready();
    vi.spyOn(citationsApi, "getCitations").mockResolvedValue(DATA.absent);
    store.setFilter("work_type", ["review"]);
    await flushPromises();
    expect(store.whole.value).toEqual(DATA.absent);
    expect(store.shown).toMatchObject({ value: null, state: "idle" });
  });
});

describe("the papers around a choice", () => {
  async function drawing() {
    const found = await ready();
    found.store.drawing = true;
    await nextTick();
    found.server.network.mockClear();
    return found;
  }

  it("are asked only once a paper is chosen, the most linked first and thirty of them", async () => {
    const { server, store } = await drawing();
    await flushPromises();
    expect([store.graph.state, store.shown.state]).toEqual(["idle", "idle"]);
    expect(server.asks()).toEqual([]);
    store.addAround(OVERVIEW);
    store.addAround(OVERVIEW);
    await flushPromises();
    expect(store.settings.around).toEqual([OVERVIEW]);
    expect(server.asks()).toEqual([{ around: [OVERVIEW], limit: "30" }]);
    expect(store.graph.value).toEqual(DATA.around.one);
    expect(store.newest).toEqual(DATA.around.one);
  });

  it("leave the sort out of the graph's question and the number out of the table's", async () => {
    const { server, store } = await drawing();
    store.adopt({ ...defaults(), around: [OVERVIEW], direction: "cites", minCitedBy: 2, minCites: 3, sort: "year", desc: true, filters: [REVIEWS], find: "twin" });
    await flushPromises();
    const both = { around: [OVERVIEW], direction: "cites", min_cited_by: "2", min_cites: "3", filter: [REVIEWS], find: "twin" };
    expect(server.asks()).toEqual([{ ...both, limit: "30" }]);
    store.drawing = false;
    await flushPromises();
    expect(server.asks()[1]).toEqual({ ...both, sort: "year", desc: "true" });
    expect(store.graph.value).toBeNull();
  });

  it("keep the number asked for when a paper is added", async () => {
    const { server, store } = await drawing();
    store.setMany(null);
    store.addAround(OVERVIEW);
    store.addAround(HOLM);
    await flushPromises();
    expect(server.asks()).toEqual([{ around: [OVERVIEW, HOLM] }]);
    store.setMany(20);
    store.removeAround(OVERVIEW);
    await flushPromises();
    expect(server.asks()[1]).toEqual({ around: [HOLM], limit: "20" });
  });

  it("turn a direction off and on, but never both off", async () => {
    const { store } = await drawing();
    expect(store.setDirection("cites", false)).toBe(true);
    expect(store.settings.direction).toBe("cited-by");
    expect(store.setDirection("cited-by", false)).toBe(false);
    expect(store.settings.direction).toBe("cited-by");
    expect(store.setDirection("cited-by", true)).toBe(true);
    expect(store.settings.direction).toBe("cited-by");
    store.setDirection("cites", true);
    expect(store.settings.direction).toBe("both");
    store.setDirection("cited-by", false);
    expect(store.settings.direction).toBe("cites");
  });

  it.each([true, false])("drop a paper the network no longer has, name it, and ask once more (drawing: %s)", async (drawn) => {
    const { server, store } = await drawing();
    store.drawing = drawn;
    await flushPromises();
    server.network.mockClear();
    store.adopt({ ...defaults(), around: ["gone", OVERVIEW] });
    await flushPromises();
    expect(store.settings.around).toEqual([OVERVIEW]);
    expect(store.dropped).toEqual(["gone"]);
    expect(server.asks().map((ask) => ask.around)).toEqual([["gone", OVERVIEW], [OVERVIEW]]);
    store.addAround(HOLM);
    expect(store.dropped).toEqual([]);
  });

  it("go back to the start when every paper chosen is gone", async () => {
    const { server, store } = await drawing();
    server.network.mockImplementation((ask) => Promise.resolve({ ...DATA.around.gone, papers: [], edges: [], around: { ...DATA.around.gone.around!, chosen: [], missing: ask.around as string[] } }));
    store.adopt({ ...defaults(), around: ["gone"] });
    await flushPromises();
    expect(store.settings.around).toEqual([]);
    expect(store.dropped).toEqual(["gone"]);
    expect(store.graph).toMatchObject({ value: null, state: "idle" });
    expect(store.newest).toEqual(DATA.whole);
    expect(server.asks()).toHaveLength(1);
  });

  it("are the last change's, whichever order three answers come in", async () => {
    const { server, store } = await drawing();
    const pending: ((found: CitationsNetwork) => void)[] = [];
    server.network.mockImplementation(() => new Promise((resolve) => pending.push(resolve)));
    store.adopt({ ...defaults(), around: [OVERVIEW, HOLM] });
    await nextTick();
    store.setMany(null);
    await nextTick();
    store.removeAround(HOLM);
    await nextTick();
    store.setFilter("work_type", ["poster"]);
    await nextTick();
    expect(pending).toHaveLength(4);
    pending[3]!(DATA.around.none);
    await flushPromises();
    for (const [index, late] of [DATA.around.two, DATA.around.two, DATA.around.one].entries()) pending[index]!(late);
    await flushPromises();
    expect(store.graph).toMatchObject({ value: DATA.around.none, state: "ready" });
  });

  it("hold back a chosen paper the graph does not draw", async () => {
    const { store } = await drawing();
    store.select(ANOMALY);
    expect(store.hidden).toBe(false);
    store.addAround(OVERVIEW);
    await flushPromises();
    expect(store.hidden).toBe(true);
    store.select(HOLM);
    expect(store.hidden).toBe(false);
  });

  it("lose the filters, the directions and the minimums with Clear filters, and nothing else", async () => {
    const { store } = await drawing();
    store.adopt({ ...defaults(), around: [OVERVIEW], direction: "cites", minCitedBy: 2, minCites: 3, filters: [POSTERS], find: "x", many: 50, names: true });
    store.clearFilters();
    expect(store.settings).toEqual({ ...defaults(), around: [OVERVIEW], many: 50, names: true });
  });

  it("are asked for by nothing once the page is left", async () => {
    const { server, store } = await drawing();
    store.adopt({ ...defaults(), around: ["gone", OVERVIEW] });
    await flushPromises();
    server.network.mockClear();
    store.leave();
    store.setMany(10);
    await flushPromises();
    expect(server.asks()).toEqual([]);
    expect(store.graph.value).toBeNull();
    expect(store.dropped).toEqual([]);
  });
});
