import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { GraphTopic, TopicGraph } from "@/api/generated/api/topic-graph";

import { unmountAll } from "./helpers";
import { articles, stubPage } from "./paper-dom";
import { button, chosen, click, popup, prepare, settled, topicsAt } from "./topics-dom";
import { ANOMALY, FACTORY, GRAPH, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async (original) => (await import("./topics-fixture")).headless(original));

beforeEach(() => {
  stubPage();
  prepare();
});
afterEach(() => {
  unmountAll();
  vi.unstubAllGlobals();
});

const card = () => popup()!.querySelector("[data-link-card]") as HTMLElement;
const citekeys = () => [...card().querySelectorAll("[data-papers-table] tbody tr")].map((row) => row.querySelector("td")!.textContent!.trim());
const OVERLAP = { a: ANOMALY, b: TWIN, jaccard: 0.2, overlap_coeff: 0.5, p_value: 0.01, shared: [FACTORY] };

const at = (a: string, b: string, graph: Partial<TopicGraph> = {}, more = "") =>
  topicsAt(`/corpus/topics/graph?pin=${encodeURIComponent(TWIN)}&link=${encodeURIComponent(a)}&link=${encodeURIComponent(b)}${more}`, 1440, () => topicsServer(() => Promise.resolve({ ...GRAPH, ...graph })));

const only = (members: Record<string, number[]>): GraphTopic[] =>
  GRAPH.topics.map((topic) => (members[topic.label] ? { ...topic, members: members[topic.label]!.map((index) => GRAPH.topics.find((one) => one.label === TWIN)!.members[index]!) } : topic));

describe("a link's popup", () => {
  it("names both topics and how they are linked, and lists the papers in both", async () => {
    await at(TWIN, ANOMALY, { edges_overlap: [OVERLAP] });
    expect(chosen()).toBe(`${TWIN} and ${ANOMALY}`);
    expect(card().firstElementChild!.textContent).toBe("Shares papers · Semantically near");
    const held = new Set(GRAPH.topics.find((topic) => topic.label === ANOMALY)!.members.map((member) => member.citekey));
    const both = GRAPH.topics.find((topic) => topic.label === TWIN)!.members.map((member) => member.citekey).filter((citekey) => held.has(citekey));
    expect(citekeys()).toEqual(both);
    expect(card().querySelector("h3")!.textContent).toBe(both.length === 1 ? "The paper in both" : `The ${both.length} papers in both`);
    await click(button(ANOMALY, card()));
    expect(chosen()).toBe(ANOMALY);
  });

  it("counts one paper as one", async () => {
    await at(TWIN, ANOMALY, { topics: only({ [TWIN]: [0, 1], [ANOMALY]: [1] }) });
    expect(card().querySelector("h3")!.textContent).toBe("The paper in both");
    expect(card().textContent).toContain("1 paper");
  });

  it("counts several papers", async () => {
    await at(TWIN, ANOMALY, { topics: only({ [TWIN]: [0, 1, 2], [ANOMALY]: [1, 2] }) });
    expect(card().querySelector("h3")!.textContent).toBe("The 2 papers in both");
  });

  it("shows the keywords of each emergent topic", async () => {
    await at("topic-0", "topic-1");
    expect([...card().querySelectorAll("[data-keywords]")]).toHaveLength(2);
    unmountAll();
    await at(TWIN, "topic-0");
    expect([...card().querySelectorAll("[data-keywords]")].map((line) => line.textContent)).toEqual(["Keywords: twin, synthetic, sample, state, digital, decision"]);
  });

  it("shows the closest pair of two near topics that share no paper", async () => {
    const [one, other] = GRAPH.topics.find((topic) => topic.label === TWIN)!.members;
    const edges_semantic = [{ a: ANOMALY, b: TWIN, similarity: 0.7, bridge: [one!.citekey, "elsewhere"] }];
    await at(TWIN, ANOMALY, { topics: only({ [TWIN]: [0], [ANOMALY]: [1] }), edges_semantic });
    expect(card().textContent).toContain("These topics share no paper. The closest pair:");
    expect(citekeys()).toEqual([one!.citekey, "elsewhere"]);
    expect(other).toBeDefined();
    expect(card().firstElementChild!.textContent).toBe("Semantically near");
  });

  it("has no closest pair to show for a link the stored files disagree on", async () => {
    await at(TWIN, ANOMALY, { topics: only({ [TWIN]: [0], [ANOMALY]: [1] }), edges_overlap: [OVERLAP], edges_semantic: [] });
    expect(citekeys()).toEqual([]);
  });

  it("opens a paper in place of the table", async () => {
    await at(TWIN, ANOMALY, { topics: GRAPH.topics.map((topic) => (topic.label === ANOMALY ? { ...topic, members: GRAPH.topics.find((one) => one.label === TWIN)!.members } : topic)) });
    await click(button(FACTORY, card()));
    await vi.waitFor(() => expect(articles()).toHaveLength(3));
    await click(button("‹ Details", popup()!));
    await settled();
    expect(chosen()).toBe(`${TWIN} and ${ANOMALY}`);
  });

  it("closes when a filter takes the link away", async () => {
    const { topics } = await at(TWIN, ANOMALY);
    topics.setFamily("semantic", false);
    await settled();
    expect([popup(), topics.settings.link]).toEqual([null, null]);
  });
});
