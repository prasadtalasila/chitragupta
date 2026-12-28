import { flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it } from "vitest";
import { nextTick } from "vue";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import { defaults } from "@/citations/query";
import { useCitationsStore } from "@/stores/citations";

import { ANOMALY, DATA, HOLM, OVERVIEW, POSTERS, REVIEWS, serve } from "./citations-fixture";

beforeEach(() => setActivePinia(createPinia()));

async function ready() {
  const server = serve();
  const store = useCitationsStore();
  store.enter();
  await flushPromises();
  return { server, store };
}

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

  it("have the network read again when they name a paper it did not", async () => {
    const { server, store } = await drawing();
    const added = { ...DATA.around.one.papers[1]!, id: "W1000000099" };
    server.network.mockImplementation((ask) => Promise.resolve(ask.around ? { ...DATA.around.one, papers: [...DATA.around.one.papers, added] } : { ...DATA.whole, papers: [...DATA.whole.papers, added] }));
    store.addAround(OVERVIEW);
    await flushPromises();
    expect(server.asks().map((ask) => Boolean(ask.around))).toEqual([true, false, true]);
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
