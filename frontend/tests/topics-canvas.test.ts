import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import type { TopicGraph } from "@/api/generated/api/topic-graph";
import type { DiscoverPath } from "@/api/generated/corpus/discover";
import { useThemeStore } from "@/stores/theme";

import { unmountAll } from "./helpers";
import { button, chosen, click, popup, prepare, settled, switchTo, topicsAt } from "./topics-dom";
import { ANOMALY, answerFor, aroundOf, DATA, element, GRAPH, ids, last, made, pane, placesOf, STANDARDS, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async (original) => (await import("./topics-fixture")).headless(original));

beforeEach(() => {
  prepare();
  still(true);
});
afterEach(() => {
  unmountAll();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

function still(reduced: boolean): void {
  vi.stubGlobal("matchMedia", (media: string) => ({ media, matches: reduced && media.includes("reduced-motion"), addEventListener() {}, removeEventListener() {} }));
}

const graph = (query = `?pin=${encodeURIComponent(TWIN)}`, server?: typeof topicsServer) => topicsAt(`/corpus/topics/graph${query}`, 1440, server);
const host = () => document.querySelector("[data-topic-canvas]") as HTMLElement;
const legend = () => [...document.querySelectorAll('[aria-label="Legend"] li')].map((item) => item.textContent!.trim());
const named = () => last().nodes().filter((node) => node.data("label") !== "").length;
const outside = () => last().nodes().filter((node) => { const { x, y } = node.renderedPosition(); return x < 0 || y < 0 || x > pane.width || y > pane.height; }).length;

describe("the topic graph", () => {
  it("draws nothing until a topic is chosen, and offers the groups", async () => {
    const { topics } = await graph("");
    expect(document.querySelector("#topics-start")!.textContent).toBe("Choose a topic to draw what surrounds it");
    expect([made.length, document.querySelector("[data-topic-toolbar]")]).toEqual([0, null]);
    await click(button("Show groups"));
    expect([topics.settings.grouped, made.length]).toEqual([true, 1]);
    await click(button("Groups shown"));
    expect(document.querySelector("#topics-start")).not.toBeNull();
  });

  it("draws the chosen topic in the middle of the ones around it, with a legend of what is drawn", async () => {
    await graph();
    expect(element(`t:${TWIN}`).hasClass("chosen")).toBe(true);
    expect(last().edges()).toHaveLength(4);
    expect(outside()).toBe(0);
    expect(legend()).toEqual(["a topic you chose", "seed", "emergent", "shares papers", "semantically near", "bigger = more papers"]);
    expect([host().getAttribute("role"), host().tabIndex, host().getAttribute("aria-label")]).toEqual(["img", 0, expect.stringContaining(`The topic graph around ${TWIN}: 5 topics`)]);
    expect(document.querySelector("#__________cytoscape_stylesheet")?.hasAttribute("hidden")).toBe(true);
  });

  it("is moved and zoomed by hand, between a tenth and four times, and its topics are not", async () => {
    await graph();
    expect([last().userPanningEnabled(), last().userZoomingEnabled(), last().minZoom(), last().maxZoom(), last().autoungrabify()]).toEqual([true, true, 0.1, 4, true]);
  });

  it("shows the names at first; the button takes them away and back without moving a topic", async () => {
    const { router } = await graph();
    const before = placesOf();
    expect(named()).toBe(5);
    await click(button("Names"));
    expect([named(), placesOf()]).toEqual([0, before]);
    expect(router.currentRoute.value.query.names).toBe("0");
    await click(button("Names"));
    expect([named(), placesOf()]).toEqual([5, before]);
  });

  it("names the topic or group under the pointer, a hidden name on the canvas too", async () => {
    await graph(`?pin=${encodeURIComponent(TWIN)}&names=0`);
    element(`t:${ANOMALY}`).emit("mouseover");
    expect([host().title, element(`t:${ANOMALY}`).hasClass("pointed")]).toEqual([`${ANOMALY}: 2 papers`, true]);
    element(`t:${ANOMALY}`).emit("mouseout");
    expect([host().hasAttribute("title"), last().nodes(".pointed").length]).toEqual([false, 0]);
    unmountAll();
    await graph("?grouped=1&groups=2", () => topicsServer(() => Promise.resolve({ ...GRAPH, topics: GRAPH.topics.map((topic) => ({ ...topic, members: topic.members.slice(0, 1) })) })));
    element("g:topic-0 +1").emit("mouseover");
    expect(host().title).toBe("topic-0 +1");
  });

  it("names one paper as one", async () => {
    await graph(undefined, () => topicsServer(() => Promise.resolve({ ...GRAPH, topics: GRAPH.topics.map((topic) => ({ ...topic, members: topic.members.slice(0, 1) })) })));
    element(`t:${ANOMALY}`).emit("mouseover");
    expect(host().title).toBe(`${ANOMALY}: 1 paper`);
  });

  it("opens a topic, a link and a group on a press, and nothing for a bundle or empty space", async () => {
    const { topics } = await graph();
    element(`t:${ANOMALY}`).emit("tap");
    await settled();
    expect([chosen(), element(`t:${ANOMALY}`).hasClass("selected")]).toEqual([ANOMALY, true]);
    last().edges(`[a = "${ANOMALY}"]`)[0]!.emit("tap");
    await settled();
    expect([topics.settings.link, last().edges(".selected").length]).toEqual([[ANOMALY, TWIN], 1]);
    await click(popup()!.querySelector('[aria-label="Close"]') as HTMLElement);
    expect(document.activeElement).toBe(host());
    last().emit("tap");
    unmountAll();
    await graph("?grouped=1&groups=2");
    last().edges()[0]!.emit("tap");
    await settled();
    expect(popup()).toBeNull();
    element("g:topic-0 +1").emit("tap");
    await settled();
    expect(chosen()).toBe("topic-0 +1");
  });

  it("looks again for where it stands before each press and on being pointed at", async () => {
    await graph();
    const renderer = vi.spyOn(last() as unknown as { renderer(): unknown }, "renderer");
    for (const type of ["pointerenter", "pointerdown"]) host().dispatchEvent(new Event(type));
    expect(renderer).toHaveBeenCalledTimes(2);
  });

  it("zooms by a quarter with + and −, and Fit brings every topic back", async () => {
    await graph();
    const zoom = last().zoom();
    await click(document.querySelector('[aria-label="Zoom in"]') as HTMLElement);
    expect(last().zoom()).toBeCloseTo(zoom * 1.25);
    await click(document.querySelector('[aria-label="Zoom out"]') as HTMLElement);
    expect(last().zoom()).toBeCloseTo(zoom);
    last().panBy({ x: 5000, y: 0 });
    expect(outside()).toBe(5);
    await click(button("Fit"));
    expect(outside()).toBe(0);
  });

  it("is made smaller to fit a small pane, with names that can still be read", async () => {
    Object.assign(pane, { width: 200, height: 170 });
    await graph();
    expect(last().zoom()).toBeLessThan(1);
    expect(element(`t:${TWIN}`).numericStyle("font-size") * last().zoom()).toBeGreaterThanOrEqual(9);
  });

  it("goes back to the start when the last chosen topic is removed", async () => {
    const { topics } = await graph();
    topics.togglePin(TWIN);
    await settled();
    expect(document.querySelector("#topics-start")).not.toBeNull();
  });

  it("is not enlarged past reading size in a large pane", async () => {
    Object.assign(pane, { width: 5000, height: 5000 });
    await graph();
    expect(last().zoom()).toBe(1.25);
  });

  it("says that it looks, while the topics around a first choice are on their way from the groups", async () => {
    const { topics, fetched } = await graph("?grouped=1&groups=2");
    fetched.asked.mockImplementation((ask) => (ask.around ? new Promise(() => {}) : Promise.resolve(answerFor(ask))));
    topics.togglePin(TWIN);
    await settled();
    expect(document.querySelector("[data-topics-view]")!.textContent).toContain("Looking for the topics around your choice…");
  });

  it("is fitted when its pane first has a size and at each new one, until the person moves it", async () => {
    pane.width = 0;
    await graph();
    pane.width = 900;
    last().emit("resize");
    expect(outside()).toBe(0);
    pane.width = 200;
    last().emit("resize");
    expect(outside()).toBe(0);
    const { zoom, pan } = { zoom: last().zoom(), pan: { ...last().pan() } };
    last().emit("dragpan");
    pane.width = 900;
    last().emit("resize");
    expect([last().zoom(), last().pan()]).toEqual([zoom, pan]);
  });

  it("is fitted when its pane shows again if other topics came behind a tab, and left as it was moved if none did", async () => {
    const { topics } = await graph();
    const tab = (width: number) => {
      pane.width = width;
      last().emit("resize");
    };
    last().panBy({ x: 5000, y: 0 });
    last().emit("dragpan");
    const moved = { ...last().pan() };
    tab(0);
    topics.select(ANOMALY);
    await settled();
    topics.select(null);
    await settled();
    tab(900);
    expect([last().pan(), outside()]).toEqual([moved, 5]);
    tab(0);
    topics.togglePin(STANDARDS);
    await settled();
    tab(900);
    expect([element(`t:${STANDARDS}`).hasClass("chosen"), outside()]).toEqual([true, 0]);
  });

  it("repaints from the tokens when the theme changes, and lets cytoscape go on leaving the view", async () => {
    await graph();
    const cy = last();
    const style = vi.spyOn(cy, "style");
    useThemeStore().toggle();
    await settled();
    expect(style).toHaveBeenCalledTimes(1);
    await switchTo("table");
    expect(cy.destroyed()).toBe(true);
  });

  it("draws the topics a path passes through, although they are out of reach", async () => {
    const labels = Array.from({ length: 3 }, (_, index) => `far ${index}`);
    const topic = GRAPH.topics[0]!;
    const near = (a: string, b: string) => ({ a, b, similarity: 0.5, bridge: ["p", "q"] });
    const whole: TopicGraph = { ...GRAPH, topics: [TWIN, STANDARDS, ...labels].map((label) => ({ ...topic, label })), edges_semantic: [near(TWIN, "far 0"), near("far 0", "far 1"), near("far 1", STANDARDS)], edges_overlap: [] };
    const hops = [[TWIN, "far 0"], ["far 0", "far 1"], ["far 1", STANDARDS]].map(([a, b], index) => ({ a: a!, b: b!, family: "semantic", strength: 1, index, evidence: [] }));
    await graph(`?pin=${encodeURIComponent(TWIN)}&pin=${encodeURIComponent(STANDARDS)}&ask=path-semantic`, () => {
      const server = topicsServer(() => Promise.resolve(whole));
      server.asked.mockImplementation((ask) => Promise.resolve(ask.path ? { ...(DATA.pathSemantic as DiscoverPath), hops } : ask.around ? { ...aroundOf(ask), topics: [TWIN, STANDARDS].map((label) => ({ label, step: 0, shared: 0 })) } : answerFor(ask)));
      return server;
    });
    expect(last().nodes(".path").map((node) => node.data("name")).sort()).toEqual([TWIN, "far 0", "far 1", STANDARDS].sort());
    expect(last().edges(".path")).toHaveLength(3);
    expect(ids()).not.toContain("t:far 2");
  });

  it("says why the topics around a choice could not be read, with Try again", async () => {
    let fail = true;
    await graph(undefined, () => {
      const server = topicsServer();
      server.asked.mockImplementation((ask) => (ask.around && fail ? Promise.reject(new Refusal("no answer")) : Promise.resolve(answerFor(ask))));
      return server;
    });
    expect(document.querySelector("[data-topics-view]")!.textContent).toContain("while the server is not answering");
    fail = false;
    await click(button("Try again"));
    expect(ids()).toContain(`t:${TWIN}`);
  });

  it("names a topic that is gone from the graph, and draws the rest", async () => {
    const { topics } = await graph(`?pin=gone&pin=${encodeURIComponent(TWIN)}`);
    const note = () => document.querySelector("[data-dropped]")!.textContent!.trim();
    expect(note()).toBe("gone is no longer in the graph, and was taken out of your choice.");
    expect(ids()).toContain(`t:${TWIN}`);
    topics.dropped = ["a", "b"];
    await settled();
    expect(note()).toBe("a, b are no longer in the graph, and were taken out of your choice.");
  });
});
