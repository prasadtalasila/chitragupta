import { flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import { Refusal } from "@/api/client";
import type { TopicGraph } from "@/api/generated/api/topic-graph";
import * as topicsApi from "@/api/topics";
import { shellCommand } from "@/console/text";
import { useConsoleStore } from "@/stores/console";
import { useLayoutStore } from "@/stores/layout";
import { useTopicsStore } from "@/stores/topics";

import { ANOMALY, DATA, EMERGENT, filtered, GRAPH, STANDARDS, topicsServer, TWIN, USE } from "./topics-fixture";

beforeEach(() => setActivePinia(createPinia()));
afterEach(() => vi.restoreAllMocks());

async function ready() {
  const server = topicsServer();
  const store = useTopicsStore();
  await flushPromises();
  return { server, store };
}

describe("the topic store", () => {
  it("loads the graph and the default cut, leaving out origins when every class is chosen", async () => {
    const { server, store } = await ready();
    expect(store.graph).toMatchObject({ value: GRAPH, state: "ready", problem: null });
    expect(server.loaded).toHaveBeenCalledWith(undefined);
    expect(server.asks).toEqual([{ groups: "8", origins: undefined }]);
    expect(store.cut.value).toEqual(DATA.groups["5"]);
    expect([store.topic.state, store.rings.state, store.answered.state, store.bridges.state, store.paper.state]).toEqual(["idle", "idle", "idle", "idle", "idle"]);
    expect(useLayoutStore().consoleShown).toBe(false);
    expect(useConsoleStore().entries.map((entry) => [entry.command ?? entry.title, entry.failed])).toEqual([[shellCommand(DATA.groups["5"]!.command), false]]);
  });

  it("says why a read failed, and offline when the server did not answer", async () => {
    vi.spyOn(topicsApi, "discover").mockRejectedValue(new Refusal("no answer"));
    vi.spyOn(topicsApi, "getTopicGraph").mockRejectedValue(new Refusal("500", "boom"));
    const store = useTopicsStore();
    await flushPromises();
    expect(store.graph).toMatchObject({ value: null, state: "error", problem: "The list could not load (500: boom)." });
    expect(store.cut.state).toBe("offline");
    vi.spyOn(topicsApi, "getTopicGraph").mockResolvedValue(GRAPH);
    store.graph.retry();
    expect(store.graph.state).toBe("loading");
    await flushPromises();
    expect(store.graph.state).toBe("ready");
    store.settings.pins = [TWIN];
    vi.spyOn(topicsApi, "getTopicGraph").mockRejectedValue(new Refusal("no answer"));
    store.graph.retry();
    await flushPromises();
    expect([store.graph.value, store.settings.pins]).toEqual([null, [TWIN]]);
  });

  it("drops an answer asked for settings since changed, whether it came or failed", async () => {
    const pending: { resolve: (graph: TopicGraph) => void; reject: (error: Error) => void }[] = [];
    vi.spyOn(topicsApi, "discover").mockResolvedValue(DATA.groups["2"]!);
    vi.spyOn(topicsApi, "getTopicGraph").mockImplementation(() => new Promise((resolve, reject) => pending.push({ resolve, reject })));
    const store = useTopicsStore();
    store.settings.origins = ["seed"];
    await nextTick();
    store.settings.origins = ["emergent"];
    await nextTick();
    pending[0]!.resolve(GRAPH);
    pending[1]!.reject(new Error("late"));
    await flushPromises();
    expect(store.graph.state).toBe("loading");
    pending[2]!.resolve(EMERGENT);
    await flushPromises();
    expect(store.graph.value).toEqual(EMERGENT);
  });

  it("asks nothing about a pair until an answer is chosen", async () => {
    const { server, store } = await ready();
    store.settings.pins = [TWIN, ANOMALY];
    await flushPromises();
    expect(store.answered.state).toBe("idle");
    expect(server.asks.some((ask) => ask.why || ask.path)).toBe(false);
  });

  it("refuses a route's answer of another view", async () => {
    vi.spyOn(topicsApi, "getTopicGraph").mockResolvedValue(GRAPH);
    vi.spyOn(topicsApi, "discover").mockResolvedValue(DATA.why);
    const store = useTopicsStore();
    await flushPromises();
    expect(store.cut).toMatchObject({ state: "error", problem: "The list could not load (shape: why)." });
  });

  it("asks for the chosen topic, paper, rings, bridges and answer with the settings each depends on", async () => {
    const { server, store } = await ready();
    Object.assign(store.settings, { sel: TWIN, paper: "sample_dt_factory_2022", pins: [TWIN, ANOMALY], open: [TWIN, ANOMALY], families: ["semantic"], origins: ["seed"], answer: "why" });
    await flushPromises();
    expect(server.asks.slice(1)).toEqual(
      expect.arrayContaining([
        { phrase: TWIN, origins: "seed" },
        { paper: "sample_dt_factory_2022", origins: "seed" },
        { compare: [TWIN, ANOMALY], origins: "seed" },
        { phrase: TWIN, hops: "2", family: "semantic", origins: "seed" },
        { phrase: ANOMALY, hops: "2", family: "semantic", origins: "seed" },
        { why: [TWIN, ANOMALY], origins: "seed" },
      ]),
    );
    expect(store.rings.value).toHaveLength(2);
    store.ask("path-semantic");
    await flushPromises();
    expect(server.asks.at(-1)).toEqual({ path: [TWIN, ANOMALY], family: "semantic" });
    store.ask("grid");
    store.setInflation(1.5);
    await flushPromises();
    expect(server.asks.at(-1)).toEqual({ clusters: "true", inflation: "1.5", origins: "seed" });
    expect(store.answered.value).toEqual(DATA.clusters15);
    store.ask("uncovered");
    await flushPromises();
    expect(store.answered.state).toBe("idle");
  });

  it("closes a pair's answer when the pair goes, and a path when its family does", async () => {
    const { store } = await ready();
    store.settings.pins = [TWIN, STANDARDS];
    store.ask("path-semantic");
    await flushPromises();
    store.setFamily("overlap", false);
    await nextTick();
    expect(store.settings.answer).toBe("path-semantic");
    store.setFamily("overlap", true);
    store.setFamily("semantic", false);
    await nextTick();
    expect(store.settings.answer).toBeNull();
    store.ask("why");
    store.togglePin(STANDARDS);
    await nextTick();
    expect(store.settings.answer).toBeNull();
    store.ask("grid");
    store.togglePin(ANOMALY);
    await nextTick();
    expect(store.settings.answer).toBe("grid");
  });

  it("unpins, unselects and closes a topic the Nodes choice takes off the graph", async () => {
    const { store } = await ready();
    Object.assign(store.settings, { pins: [TWIN, "topic-0"], open: [TWIN, "topic-0"], sel: TWIN });
    store.setOrigin("seed", false);
    store.setOrigin("keyword", false);
    store.setOrigin("corroborated", false);
    await flushPromises();
    expect(store.settings).toMatchObject({ origins: ["emergent"], pins: ["topic-0"], open: ["topic-0"], sel: null });
    store.settings.sel = "topic-1";
    store.setOrigin("seed", true);
    await flushPromises();
    expect(store.settings.sel).toBe("topic-1");
  });

  it("refuses to leave no class or no family, and caps the open topics at three", async () => {
    const { store } = await ready();
    expect(store.setFamily("overlap", false)).toBe(true);
    expect(store.setFamily("semantic", false)).toBe(false);
    expect(store.settings.families).toEqual(["semantic"]);
    for (const origin of ["seed", "keyword", "corroborated"] as const) expect(store.setOrigin(origin, false)).toBe(true);
    expect(store.setOrigin("emergent", false)).toBe(false);
    expect([TWIN, ANOMALY, STANDARDS, "topic-0"].map((label) => store.toggleOpen(label))).toEqual([true, true, true, false]);
    expect(store.toggleOpen(TWIN)).toBe(true);
    expect(store.settings.open).toEqual([ANOMALY, STANDARDS]);
  });

  it("keeps one selection at a time: a topic, a group or a paper", async () => {
    const { store } = await ready();
    store.select(TWIN);
    store.selectGroup("topic-0 +1");
    expect([store.settings.sel, store.group]).toEqual([null, "topic-0 +1"]);
    store.selectPaper("sample_dt_factory_2022");
    expect([store.group, store.settings.paper]).toEqual([null, "sample_dt_factory_2022"]);
    store.select(ANOMALY);
    expect([store.settings.sel, store.settings.paper]).toEqual([ANOMALY, null]);
    store.setGroups(2.6);
    store.setGroups(-4);
    expect(store.settings.groups).toBe(1);
    store.toggleExpanded("a");
    store.toggleExpanded("b");
    store.toggleExpanded("a");
    expect(store.expanded).toEqual(["b"]);
    store.ask("grid");
    store.ask("grid");
    expect(store.settings.answer).toBeNull();
  });
});

describe("the topic store's draft summary", () => {
  it("is fetched once beside the graph and kept apart from it", async () => {
    const server = topicsServer(undefined, USE);
    const store = useTopicsStore();
    await flushPromises();
    expect(store.use).toMatchObject({ value: USE, state: "ready" });
    store.setFamily("overlap", false);
    store.settings.origins = ["seed"];
    await flushPromises();
    expect(server.used).toHaveBeenCalledTimes(1);
    expect(store.graph.value).toEqual(filtered("seed"));
  });

  it("leaves the graph loaded when the summary is refused", async () => {
    topicsServer();
    const store = useTopicsStore();
    await flushPromises();
    expect(store.use).toMatchObject({ value: null, state: "error" });
    expect(store.graph.state).toBe("ready");
  });
});
