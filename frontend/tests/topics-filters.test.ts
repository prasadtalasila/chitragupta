import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { chipsOf, without } from "@/topics/filters";
import { defaults } from "@/topics/query";

import { unmountAll } from "./helpers";
import { button, click, prepare, rows, settled, topicsAt } from "./topics-dom";
import { ANOMALY, filtered, GRAPH, ids, STANDARDS, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async (original) => (await import("./topics-fixture")).headless(original));

beforeEach(prepare);
afterEach(() => unmountAll());

const pin = (label = TWIN) => `pin=${encodeURIComponent(label)}`;
const filters = () => document.querySelector("[data-topic-toolbar] [data-filters]") as HTMLElement;
const chips = () => [...document.querySelectorAll("[data-topic-toolbar] [data-chip]")].map((chip) => chip.textContent!.trim());
const toolbar = () => document.querySelector("[data-topic-toolbar]") as HTMLElement;
const papers = () => document.querySelector('[aria-label="Papers at least"]') as HTMLInputElement;

async function tick(value: string, on: boolean): Promise<HTMLInputElement> {
  const box = document.querySelector(`[data-choice="${value}"]`) as HTMLInputElement;
  box.checked = on;
  box.dispatchEvent(new Event("change", { bubbles: true }));
  await settled();
  return box;
}

describe("the chips of the topic filters", () => {
  it("say each filter that is set, Steps only where something is pinned", () => {
    expect(chipsOf(defaults())).toEqual([]);
    const set = { ...defaults(), pins: ["a"], hops: "all" as const, origins: ["seed" as const, "emergent" as const], families: ["semantic" as const], papers: 3 };
    expect(chipsOf(set).map((chip) => chip.text)).toEqual(["Steps: all", "Topics: seed or emergent", "Links: semantic nearness", "Papers: ≥ 3"]);
    expect(chipsOf({ ...set, hops: "2" })[0]!.text).toBe("Steps: 2");
    expect(chipsOf({ ...set, pins: [] }).map((chip) => chip.name)).toEqual(["topics", "links", "papers"]);
    for (const { name } of chipsOf(set)) expect(chipsOf({ ...set, ...without(name) }).map((chip) => chip.name)).not.toContain(name);
  });
});

describe("the Filters button of the topics", () => {
  it("holds Steps, Topics, Links and Papers, and asks the core at once", async () => {
    const { fetched, topics } = await topicsAt(`/corpus/topics/graph?${pin()}`);
    await click(filters());
    const panel = document.querySelector('[role="dialog"][aria-label="Filters"]')!;
    expect([...panel.querySelectorAll("legend")].map((legend) => legend.textContent)).toEqual(["Steps", "Topics", "Links"]);
    await click(document.querySelector('[data-steps="2"]') as HTMLElement);
    expect(fetched.asks.at(-1)).toMatchObject({ around: [TWIN], steps: "2" });
    await tick("overlap", false);
    expect(fetched.asks.at(-1)).toMatchObject({ family: "semantic" });
    papers().value = "3";
    papers().dispatchEvent(new Event("change"));
    await settled();
    expect(fetched.asks.at(-1)).toMatchObject({ around: [TWIN], min_papers: "3" });
    expect(filters().textContent).toBe("Filters · 3");
    expect(topics.settings).toMatchObject({ hops: "2", families: ["semantic"], papers: 3 });
    papers().value = "-2";
    papers().dispatchEvent(new Event("change"));
    await settled();
    expect([topics.settings.papers, papers().value]).toEqual([1, "1"]);
  });

  it("has no Steps before a topic is pinned", async () => {
    await topicsAt();
    await click(filters());
    expect(document.querySelector("[data-steps]")).toBeNull();
    expect(document.querySelector('[role="dialog"][aria-label="Filters"]')!.textContent).not.toContain("always stay");
  });

  it.each([["Topics", "origins=emergent", "emergent"], ["Links", "edges=semantic", "semantic"]])("refuses to turn off the last of %s, saying why, and forgets it when reopened", async (name, query, last) => {
    await topicsAt(`/corpus/topics/table?${query}`);
    await click(filters());
    const said = () => document.querySelector(`[data-choices="${name}"] [role="status"]`)?.textContent;
    const box = await tick(last, false);
    expect([box.checked, said()]).toEqual([true, "One stays on: an empty canvas would read as an empty corpus."]);
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settled();
    await click(filters());
    expect(said()).toBeUndefined();
  });

  it("takes each filter back by its chip, with the focus on the next and then on Filters, and all by Clear filters", async () => {
    const { topics } = await topicsAt(`/corpus/topics/graph?${pin()}&hops=2&origins=seed&papers=2`);
    expect(chips()).toEqual(["Steps: 2", "Topics: seed", "Papers: ≥ 2"]);
    await click(document.querySelector('[aria-label="Remove Steps"]') as HTMLElement);
    expect([topics.settings.hops, document.activeElement?.getAttribute("aria-label")]).toEqual(["1", "Remove Topics"]);
    await click(document.querySelector('[aria-label="Remove Papers"]') as HTMLElement);
    expect(document.activeElement).toBe(filters());
    await click(button("Clear filters"));
    expect([topics.filtered, chips(), document.activeElement === filters()]).toEqual([false, [], true]);
    expect(topics.settings.pins).toEqual([TWIN]);
  });

  it("leaves the smaller topics out of the table and the groups, and says how many are left", async () => {
    const { fetched } = await topicsAt("/corpus/topics/table?papers=3");
    expect(fetched.loaded).toHaveBeenLastCalledWith(undefined, "3");
    expect(fetched.asks.at(-1)).toEqual({ groups: "8", origins: undefined, min_papers: "3" });
    expect(rows()).toEqual(["topic-0", TWIN, STANDARDS]);
    expect(toolbar().textContent).toContain("3 of 5 topics");
  });
});

describe("the topics that are drawn", () => {
  it("are the core's, with how many there are and the slider; none outside its answer", async () => {
    const more = Array.from({ length: 40 }, (_, index) => ({ ...GRAPH.topics[0]!, label: `more ${index}` }));
    const { topics, fetched } = await topicsAt(`/corpus/topics/graph?${pin()}`, 1440, () => topicsServer(() => Promise.resolve({ ...GRAPH, topics: [...GRAPH.topics, ...more] })));
    expect(ids().filter((id) => id.startsWith("t:")).sort()).toEqual(GRAPH.topics.map((topic) => `t:${topic.label}`).sort());
    expect(toolbar().textContent).toContain("5 of 5 topics");
    fetched.asked.mockImplementation((ask) => Promise.resolve({ ...answerWith(23, 60), limit: ask.limit } as never));
    topics.togglePin(ANOMALY);
    await settled();
    expect(toolbar().textContent).toContain("5 of the 23 topics within reach, 60 in all");
    const slider = document.querySelector('[aria-label="How many topics to draw"]') as HTMLInputElement;
    slider.value = "30";
    slider.dispatchEvent(new Event("change"));
    await settled();
    expect([topics.settings.many, fetched.asks.at(-1)!.limit]).toEqual([null, "30"]);

    function answerWith(total: number, corpus: number) {
      return { view: "around", command: "c", chosen: [TWIN], missing: [], steps: 1, families: [], topics: GRAPH.topics.map(({ label }) => ({ label, step: label === TWIN ? 0 : 1, shared: 0 })), total, corpus };
    }
  });

  it("keep a chosen topic the filters would leave out", async () => {
    await topicsAt(`/corpus/topics/graph?${pin(ANOMALY)}&papers=3`);
    expect(filtered(undefined, "3").topics.map((topic) => topic.label)).not.toContain(ANOMALY);
    expect(ids()).toContain(`t:${ANOMALY}`);
    expect(ids()).not.toContain("t:topic-1");
  });
});
