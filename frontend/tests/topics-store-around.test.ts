import { flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import type { DiscoverPayload } from "@/api/generated/corpus/discover";
import { useTopicsStore } from "@/stores/topics";
import { defaults } from "@/topics/query";

import { ANOMALY, answerFor, aroundOf, GRAPH, STANDARDS, topicsServer, TWIN } from "./topics-fixture";

beforeEach(() => setActivePinia(createPinia()));
afterEach(() => vi.restoreAllMocks());

async function drawing(view: "graph" | "table" = "graph") {
  const server = topicsServer();
  const store = useTopicsStore();
  store.showing = view;
  await flushPromises();
  server.asks.length = 0;
  return { server, store };
}

describe("the topics around the pinned ones", () => {
  it("are asked for once a topic is pinned, thirty of them for the graph and all of them for the table", async () => {
    const { server, store } = await drawing();
    expect(store.around.state).toBe("idle");
    store.togglePin(TWIN);
    await flushPromises();
    expect(server.asks).toEqual([{ around: [TWIN], steps: "1", family: undefined, origins: undefined, min_papers: undefined, limit: "30" }]);
    expect(store.around.value!.topics[0]).toEqual({ label: TWIN, step: 0, shared: 0 });
    store.showing = "table";
    await flushPromises();
    expect(server.asks[1]).toEqual({ around: [TWIN], steps: "1", family: undefined, origins: undefined, min_papers: undefined, limit: undefined });
    expect([store.around.value, store.near.value!.topics.length]).toEqual([null, 5]);
    store.showing = null;
    await flushPromises();
    expect(store.near.value).toBeNull();
  });

  it("follow the steps, the filters and the number", async () => {
    const { server, store } = await drawing();
    store.adopt({ ...defaults(), pins: [TWIN], hops: "all", origins: ["seed"], families: ["semantic"], papers: 2, many: null });
    await flushPromises();
    expect(server.asks).toContainEqual({ around: [TWIN], steps: "all", family: "semantic", origins: "seed", min_papers: "2", limit: undefined });
    store.setMany(20);
    await flushPromises();
    expect(server.asks.at(-1)).toMatchObject({ limit: "20" });
  });

  it("are the last change's, whichever order three answers come in", async () => {
    const { server, store } = await drawing();
    const pending: { ask: Parameters<typeof answerFor>[0]; resolve: (found: DiscoverPayload) => void }[] = [];
    server.asked.mockImplementation((ask) => (ask.around ? new Promise((resolve) => pending.push({ ask, resolve })) : Promise.resolve(answerFor(ask))));
    for (const change of [() => store.togglePin(TWIN), () => store.togglePin(ANOMALY), () => store.togglePin(TWIN)]) {
      change();
      await nextTick();
    }
    for (const { ask, resolve } of [...pending].reverse()) {
      resolve(aroundOf(ask));
      await flushPromises();
    }
    expect(store.around.value!.chosen).toEqual([ANOMALY]);
  });

  it("leave the groups when a topic is pinned, and the start when the last one goes", async () => {
    const { store } = await drawing();
    store.settings.grouped = true;
    store.togglePin(TWIN);
    expect([store.settings.grouped, store.settings.pins]).toEqual([false, [TWIN]]);
    store.togglePin(TWIN);
    await flushPromises();
    expect([store.settings.pins, store.around.value]).toEqual([[], null]);
  });

  it("drop a topic the graph no longer has, name it, and keep the rest", async () => {
    const { store } = await drawing();
    store.adopt({ ...defaults(), pins: ["gone", TWIN] });
    await flushPromises();
    expect([store.settings.pins, store.dropped]).toEqual([[TWIN], ["gone"]]);
    store.togglePin(ANOMALY);
    expect(store.dropped).toEqual([]);
  });

  it("drop one the core lacks although the graph held still names it", async () => {
    const { server, store } = await drawing();
    server.asked.mockImplementation((ask) => Promise.resolve(ask.around ? { ...aroundOf({ ...ask, around: [ANOMALY] }), missing: (ask.around as string[]).filter((label) => label === TWIN) } : answerFor(ask)));
    store.adopt({ ...defaults(), pins: [TWIN, ANOMALY] });
    await flushPromises();
    expect([store.settings.pins, store.dropped]).toEqual([[ANOMALY], [TWIN]]);
    store.leave();
    expect([store.dropped, store.showing]).toEqual([[], null]);
  });
});

describe("a chosen link", () => {
  it("is found whichever topic comes first, and is let go when the topics are not linked", async () => {
    const { store } = await drawing();
    store.chooseLink(TWIN, ANOMALY);
    expect(store.chosenLink).toMatchObject({ a: TWIN, b: ANOMALY, overlap: null, semantic: GRAPH.edges_semantic[0] });
    expect(store.detail).toBe("link");
    store.setFamily("semantic", false);
    await flushPromises();
    expect([store.settings.link, store.detail]).toEqual([null, null]);
  });

  it("is in the kinds the Links filter keeps alone", async () => {
    const edge = { a: TWIN, b: ANOMALY, jaccard: 0.2, overlap_coeff: 0.5, p_value: 0.01, shared: ["sample_dt_factory_2022"] };
    topicsServer(() => Promise.resolve({ ...GRAPH, edges_overlap: [edge] }));
    const store = useTopicsStore();
    await flushPromises();
    store.chooseLink(TWIN, ANOMALY);
    expect(store.chosenLink).toMatchObject({ overlap: edge, semantic: GRAPH.edges_semantic[0] });
    store.setFamily("overlap", false);
    expect(store.chosenLink!.overlap).toBeNull();
    store.setFamily("overlap", true);
    store.setFamily("semantic", false);
    expect(store.chosenLink!.semantic).toBeNull();
  });

  it("waits for the graph an address names it before", async () => {
    topicsServer();
    const store = useTopicsStore();
    store.adopt({ ...defaults(), link: [STANDARDS, TWIN] });
    expect([store.chosenLink, store.detail]).toEqual([null, null]);
    await flushPromises();
    expect(store.detail).toBe("link");
    store.closeDetail();
    expect(store.settings.link).toBeNull();
  });
});

describe("the groups of the graph", () => {
  it("open and close one by one, all together, and one of all", async () => {
    const { store } = await drawing();
    const labels = store.cut.value!.groups.map((group) => group.label);
    store.openAll();
    store.selectGroup(labels[0]!);
    expect(store.groupOpen).toBe(true);
    store.toggleGroup();
    expect(store.settings.opened).toEqual(labels.slice(1));
    expect(store.groupOpen).toBe(false);
    store.toggleGroup();
    expect(store.settings.opened).toEqual([...labels.slice(1), labels[0]]);
    store.closeAll();
    expect(store.settings.opened).toEqual([]);
  });
});
