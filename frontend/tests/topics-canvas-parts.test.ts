import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";


import { unmountAll } from "./helpers";
import { button, chosen, click, prepare, resize, settled, topicsAt } from "./topics-dom";
import { ANOMALY, GRAPH, last, placesOf, STANDARDS, topicsServer, TWIN } from "./topics-fixture";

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
const legend = () => [...document.querySelectorAll('[aria-label="Legend"] li')].map((item) => item.textContent!.trim());

describe("the box of chosen topics", () => {
  const box = () => document.querySelector('[role="combobox"][aria-label^="Around"]') as HTMLInputElement;
  const offered = () => [...document.querySelectorAll('[role="option"]')].map((option) => option.textContent!.trim());

  it("offers topics by name and keyword, those named so first, with their papers, and leaves out the chosen", async () => {
    const { topics } = await graph(`?pin=${encodeURIComponent(ANOMALY)}`, () => topicsServer(() => Promise.resolve({ ...GRAPH, topics: GRAPH.topics.map((topic) => (topic.label === "topic-1" ? { ...topic, members: topic.members.slice(0, 1) } : topic)) })));
    box().value = "Twin";
    box().dispatchEvent(new Event("input"));
    await settled();
    expect(offered()).toEqual([`${TWIN} 5 papers`, "topic-0 3 papers", "topic-1 1 paper"]);
    box().dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await settled();
    expect(topics.settings.pins).toEqual([ANOMALY, TWIN]);
    await click(document.querySelector(`[aria-label="Remove ${ANOMALY}"]`) as HTMLElement);
    expect(topics.settings.pins).toEqual([TWIN]);
  });
});

describe("the groups of the topic graph", () => {
  it("open all together and close, and keep it over a reload", async () => {
    const { topics, router } = await graph("?grouped=1&groups=2");
    expect(button("Close all").disabled).toBe(true);
    await click(button("Open all"));
    expect([last().nodes(".box").length, router.currentRoute.value.query.opened]).toEqual([2, "*"]);
    unmountAll();
    await graph("?grouped=1&groups=2&opened=*");
    expect(last().nodes(".box")).toHaveLength(2);
    await click(button("Close all"));
    expect(last().nodes(".group")).toHaveLength(2);
    expect(topics.settings.grouped).toBe(true);
    expect(legend()[0]).toBe("seed");
  });

  it("do not open all above sixty topics, and say so", async () => {
    const many = Array.from({ length: 61 }, (_, index) => ({ ...GRAPH.topics[0]!, label: `topic ${index}` }));
    await graph("?grouped=1&groups=2", () => topicsServer(() => Promise.resolve({ ...GRAPH, topics: many })));
    expect(button("Open all").disabled).toBe(true);
    expect(document.querySelector("#topics-open-all")!.textContent).toBe("Open all works up to 60 topics; this graph has 61.");
  });

  it("stand in a ring while they are few and closed, none over another", async () => {
    await graph("?grouped=1&groups=2");
    const [one, other] = last().nodes().map((node) => node.position());
    expect(Math.hypot(one!.x - other!.x, one!.y - other!.y)).toBeGreaterThan(100);
  });
});

describe("what a change of the topic graph moves", () => {
  it("glides to its place, and is fitted when it has arrived", async () => {
    vi.unstubAllGlobals();
    prepare();
    still(false);
    const { topics } = await graph();
    const before = placesOf();
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    topics.togglePin(ANOMALY);
    await settled();
    expect(placesOf()[`t:${STANDARDS}`]).toEqual(before[`t:${STANDARDS}`]);
    const fitted = vi.spyOn(last(), "fit");
    vi.advanceTimersByTime(300);
    expect(placesOf()[`t:${STANDARDS}`]).not.toEqual(before[`t:${STANDARDS}`]);
    expect(fitted).toHaveBeenCalledTimes(1);
    topics.togglePin(ANOMALY);
    await settled();
    last().emit("dragpan");
    vi.advanceTimersByTime(300);
    expect(fitted).toHaveBeenCalledTimes(2);
  });

  it("glides on from where the topics are when the graph changes again on the way, and does nothing more once it is left", async () => {
    vi.unstubAllGlobals();
    prepare();
    still(false);
    const { topics } = await graph();
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    topics.togglePin(ANOMALY);
    await settled();
    const id = `t:${STANDARDS}`;
    const seen = { x: placesOf()[id]!.x + 7, y: placesOf()[id]!.y + 3 };
    last().getElementById(id).position({ ...seen });
    topics.togglePin(ANOMALY);
    await settled();
    expect([placesOf()[id], last().getElementById(id).animated()]).toEqual([seen, true]);
    const gone = last();
    unmountAll();
    expect(gone.destroyed()).toBe(true);
    expect(() => vi.advanceTimersByTime(300)).not.toThrow();
  });

  it("goes there at once where the reader asked for less motion", async () => {
    const { topics } = await graph();
    topics.togglePin(ANOMALY);
    await settled();
    expect(last().nodes().toArray().some((node) => node.animated())).toBe(false);
  });

  it("is not laid out again by a choice, nor by a new width of the window", async () => {
    const { topics } = await graph();
    const added = vi.spyOn(last(), "add");
    topics.select(ANOMALY);
    await settled();
    expect(added).not.toHaveBeenCalled();
    resize(1000);
    await settled();
    expect(chosen()).toBe(ANOMALY);
  });
});
